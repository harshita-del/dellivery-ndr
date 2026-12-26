
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.agents.api_schema import AgentMessageResponse
from app.agents.decision_engine import AFFIRMATIVE_RESPONSES
from app.agents.orchestrator import process_message
from app.integrations.tms.client import TMSClient
from app.models.recovery_action import RecoveryAction
from app.services.conversation_service import ConversationService
from app.services.recovery.service import RecoveryService


class AgentMessageService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.conversation_service = ConversationService(db)

    async def process(
        self,
        shipment,
        conversation,
        message: str,
        tms_api_key: str | None = None,
    ) -> AgentMessageResponse:

        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            sender="customer",
            content=message,
        )

        context = dict(conversation.context or {})

        # Never expose stored evaluation credentials to the AI.
        agent_context = {
            key: value
            for key, value in context.items()
            if key != "encrypted_tms_api_key"
        }

        normalized_message = message.strip().lower().rstrip(".,!?")

        # Prevent repeated confirmations from scheduling again.
        if normalized_message in AFFIRMATIVE_RESPONSES:
            completed_result = await self.db.execute(
                select(RecoveryAction)
                .where(
                    RecoveryAction.shipment_id == shipment.id,
                    RecoveryAction.action_type == "reattempt",
                    RecoveryAction.status == "success",
                )
                .order_by(RecoveryAction.executed_at.desc())
                .limit(1)
            )

            completed_action = completed_result.scalar_one_or_none()

            if completed_action:
                payload = completed_action.action_payload or {}
                scheduled_date = payload.get("date")
                scheduled_slot = payload.get("slot")

                if scheduled_date and scheduled_slot:
                    response_message = (
                        "Your delivery reattempt has already been "
                        f"successfully scheduled for {scheduled_date}, "
                        f"{scheduled_slot}."
                    )
                else:
                    response_message = (
                        "Your delivery reattempt has already been "
                        "successfully scheduled."
                    )

                new_context = {
                    **agent_context,
                    "last_decision": "executed",
                    "last_action_id": str(completed_action.id),
                    "last_action_status": completed_action.status,
                    "last_action_type": "reattempt",
                    "last_action_message": response_message,
                }

                if "encrypted_tms_api_key" in context:
                    new_context["encrypted_tms_api_key"] = (
                        context["encrypted_tms_api_key"]
                    )

                await self.conversation_service.update_context(
                    conversation,
                    new_context,
                )

                await self.conversation_service.add_message(
                    conversation_id=conversation.id,
                    sender="agent",
                    content=response_message,
                )

                await self.db.commit()

                return AgentMessageResponse(
                    conversation_id=conversation.id,
                    intent="reattempt",
                    confidence=1.0,
                    decision="confirmed",
                    response_message=response_message,
                    missing_fields=[],
                    requires_customer_confirmation=False,
                )

        # Run the existing AI orchestrator.
        result = await run_in_threadpool(
            process_message,
            message,
            agent_context,
        )

        intent_result = result.intent_result
        decision = result.decision

        collected_fields = dict(
            agent_context.get("collected_fields", {})
        )

        extracted_fields = intent_result.model_dump(
            mode="json",
            exclude_none=True,
        )

        for field in (
            "requested_date",
            "requested_slot",
            "new_address",
            "new_pincode",
        ):
            if field in extracted_fields:
                collected_fields[field] = extracted_fields[field]

        response_message = decision.response_message

        if decision.decision.value == "ask_confirmation":
            new_context = {
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "pending_confirmation": {
                    "intent": intent_result.intent.value,
                    "collected_fields": collected_fields.copy(),
                },
                "last_decision": "ask_confirmation",
            }

        elif decision.decision.value == "confirmed":

            if agent_context.get("last_decision") == "executed":
                response_message = agent_context.get(
                    "last_action_message",
                    "Your delivery reattempt has already been successfully scheduled.",
                )
                new_context = dict(agent_context)

            else:
                pending = agent_context.get("pending_confirmation")

                if not pending:
                    raise ValueError(
                        "No pending confirmation found."
                    )

                if pending.get("intent") != "reattempt":
                    raise ValueError(
                        "This confirmed action is not supported yet."
                    )

                approved_fields = pending.get(
                    "collected_fields",
                    {},
                )

                requested_date = approved_fields.get("requested_date")
                requested_slot = approved_fields.get("requested_slot")

                if not requested_date or not requested_slot:
                    raise ValueError(
                        "Approved delivery date or slot is missing."
                    )

                try:
                    attempt_date = date.fromisoformat(requested_date)
                except (ValueError, TypeError) as exc:
                    raise ValueError(
                        "Approved delivery date must use YYYY-MM-DD format."
                    ) from exc

                idempotency_key = (
                       f"agent-reattempt-{conversation.id}-"
                       f"{attempt_date.isoformat()}-{requested_slot}-retry-1"
)

                async with TMSClient(api_key=tms_api_key) as client:
                    recovery_service = RecoveryService(
                        self.db,
                        client,
                    )

                    action = await recovery_service.schedule_reattempt(
                        brand_slug=shipment.brand.slug,
                        awb=shipment.awb,
                        attempt_date=attempt_date,
                        slot=requested_slot,
                        note="Customer-confirmed delivery reattempt via agent",
                        idempotency_key=idempotency_key,
                        conversation_id=conversation.id,
                    )

                response_message = (
                    "Your delivery reattempt has been successfully "
                    f"scheduled for {attempt_date.isoformat()}, "
                    f"{requested_slot}."
                )

                new_context = {
                    "last_decision": "executed",
                    "last_action_id": str(action.id),
                    "last_action_status": action.status,
                    "last_action_type": "reattempt",
                    "last_action_message": response_message,
                    "last_action_payload": {
                        "date": attempt_date.isoformat(),
                        "slot": requested_slot,
                    },
                }

        elif decision.decision.value == "ask_details":
            new_context = {
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "last_decision": "ask_details",
            }

        else:
            new_context = {}

        # Preserve the encrypted evaluator credential across turns.
        if "encrypted_tms_api_key" in context:
            new_context["encrypted_tms_api_key"] = (
                context["encrypted_tms_api_key"]
            )

        await self.conversation_service.update_context(
            conversation,
            new_context,
        )

        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            sender="agent",
            content=response_message,
        )

        await self.db.commit()

        return AgentMessageResponse(
            conversation_id=conversation.id,
            intent=intent_result.intent.value,
            confidence=intent_result.confidence,
            decision=decision.decision.value,
            response_message=response_message,
            missing_fields=decision.missing_fields,
            requires_customer_confirmation=(
                decision.requires_customer_confirmation
            ),
        )
