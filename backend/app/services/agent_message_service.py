import hashlib
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.agents.api_schema import AgentMessageResponse
from app.agents.decision_schema import DecisionType
from app.agents.decision_engine import (
    classify_confirmation,
    evaluate_intent,
)
from app.agents.orchestrator import process_message
from app.integrations.tms.client import TMSClient
from app.models.recovery_action import RecoveryAction
from app.services.conversation_service import ConversationService
from app.services.recovery.service import RecoveryService
from app.services.recovery.exceptions import RecoveryConflictError


# A reply to a confirmation prompt that names a new day or slot is a change request.
CHANGE_REQUEST = re.compile(
    r"\b(morning|afternoon|evening|today|tomorrow|monday|tuesday|wednesday|"
    r"thursday|friday|saturday|sunday|\d{1,2}(st|nd|rd|th)|\d{4}-\d{2}-\d{2})\b",
    re.IGNORECASE,
)


def reattempt_problem(requested_date: str, requested_slot: str):
    """Return (field, message) if the TMS would reject this date or slot."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    try:
        day = date.fromisoformat(requested_date)
    except ValueError:
        return "requested_date", "Which day would you like? For example, Monday."

    if day < today or day > today + timedelta(days=3):
        return "requested_date", (
            "We can only schedule from today up to 3 days ahead. "
            "Which day would you like?"
        )

    if day.weekday() == 6:
        return "requested_date", (
            "We don't deliver on Sundays. Which other day would you like?"
        )

    if requested_slot.strip().lower() not in {"morning", "afternoon", "evening"}:
        return "requested_slot", (
            "Which slot would you prefer: morning, afternoon, or evening?"
        )

    return None


class AgentMessageService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.conversation_service = ConversationService(db)

    @staticmethod
    def _idempotency_key(
        conversation_id,
        attempt_date: date,
        slot: str,
    ) -> str:
        action_identity = (
            f"reattempt:{attempt_date.isoformat()}:{slot.strip().lower()}"
        )
        digest = hashlib.sha256(
            action_identity.encode("utf-8")
        ).hexdigest()[:20]

        return f"agent-reattempt-{conversation_id}-{digest}"

    async def _find_action(
        self,
        idempotency_key: str,
    ) -> RecoveryAction | None:
        result = await self.db.execute(
            select(RecoveryAction).where(
                RecoveryAction.idempotency_key == idempotency_key
            )
        )
        return result.scalar_one_or_none()

    async def _save_agent_response(
        self,
        conversation,
        context: dict,
        response_message: str,
        *,
        decision: str,
        action: RecoveryAction | None = None,
    ) -> None:
        new_context = {
        **context,
        "last_decision": decision,
    }

        # Clear stale confirmation state once the request is no longer awaiting approval.
        if decision != "awaiting_confirmation":
            for key in (
                   "pending_confirmation",
                   "pending_intent",
                   "collected_fields",
        ):
                new_context.pop(key, None)

        if action is not None:
            new_context.update({
                "last_action_id": str(action.id),
                "last_action_status": action.status,
                "last_action_type": action.action_type,
                "last_action_message": response_message,
            })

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

    async def _process_pending_confirmation(
        self,
        *,
        shipment,
        conversation,
        message: str,
        context: dict,
        tms_api_key: str | None,
    ) -> AgentMessageResponse:
        pending = context.get("pending_confirmation") or {}
        confirmation = classify_confirmation(message)

        if confirmation is None:
            response = (
                "I have your delivery request ready. "
                "Please reply yes to confirm the scheduled delivery, "
                "or no to cancel this request."
            )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="awaiting_confirmation",
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent=pending.get("intent", "unknown"),
                confidence=1.0,
                decision="ask_confirmation",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=True,
            )

        if confirmation is False:
            new_context = {
                key: value
                for key, value in context.items()
                if key not in {
                    "pending_confirmation",
                    "pending_intent",
                    "collected_fields",
                }
            }

            response = (
                "No problem. I haven't scheduled another delivery "
                "attempt. Let me know if you'd like help with anything else."
            )

            await self.conversation_service.update_context(
                conversation,
                {
                    **new_context,
                    "last_decision": "declined",
                },
            )

            await self.conversation_service.add_message(
                conversation_id=conversation.id,
                sender="agent",
                content=response,
            )
            await self.db.commit()

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent=pending.get("intent", "unknown"),
                confidence=1.0,
                decision="no_action",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        intent = pending.get("intent")

        if intent != "reattempt":
            response = (
                "I've received your confirmation. "
                "This request needs assistance from our support team "
                "before it can be processed."
            )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="handoff_required",
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent=intent or "unknown",
                confidence=1.0,
                decision="human_handoff",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        approved_fields = pending.get("collected_fields") or {}
        requested_date = approved_fields.get("requested_date")
        requested_slot = approved_fields.get("requested_slot")

        if not requested_date or not requested_slot:
            raise ValueError(
                "The pending reattempt is missing its approved date or slot."
            )

        try:
            attempt_date = date.fromisoformat(requested_date)
        except (ValueError, TypeError) as exc:
            raise ValueError(
                "The approved delivery date must use YYYY-MM-DD format."
            ) from exc

        slot = str(requested_slot).strip().lower()

        if not slot:
            raise ValueError("The approved delivery slot is invalid.")

        idempotency_key = self._idempotency_key(
            conversation.id,
            attempt_date,
            slot,
        )

        # Check the persistent action record before making any TMS call.
        existing_action = await self._find_action(idempotency_key)

        if existing_action is not None:
            status = existing_action.status

            if status == "success":
                response = (
                    "Your delivery reattempt has already been successfully "
                    f"scheduled for {attempt_date.isoformat()}, {slot}."
                )
                decision = "executed"

            elif status == "unknown":
                response = (
                    "Your scheduling request was sent, but its final status "
                    "could not be confirmed. To avoid a duplicate booking, "
                    "please contact our support team for verification."
                )
                decision = "reconciliation_required"

            elif status == "pending":
                response = (
                    "Your delivery scheduling request is still being "
                    "processed. Please contact support if you need an update."
                )
                decision = "processing"

            else:
                response = (
                    "Your earlier scheduling request was not completed. "
                    "Please contact our support team before trying again."
                )
                decision = "failed"

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision=decision,
                action=existing_action,
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent="reattempt",
                confidence=1.0,
                decision=decision,
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        if not tms_api_key:
            raise ValueError("TMS credentials are unavailable.")

        try:
            async with TMSClient(api_key=tms_api_key) as client:
                recovery_service = RecoveryService(
                    self.db,
                    client,
                )

                action = await recovery_service.schedule_reattempt(
                    brand_slug=shipment.brand.slug,
                    awb=shipment.awb,
                    attempt_date=attempt_date,
                    slot=slot,
                    note="Customer-confirmed delivery reattempt via agent",
                    idempotency_key=idempotency_key,
                    conversation_id=conversation.id,
                )

        except RecoveryConflictError:
            # Another concurrent request may have created the same action.
            # Never issue another TMS request in response to that conflict.
            await self.db.rollback()
            existing_action = await self._find_action(idempotency_key)

            if existing_action is None:
                raise

            if existing_action.status == "success":
                response = (
                    "Your delivery reattempt has already been successfully "
                    f"scheduled for {attempt_date.isoformat()}, {slot}."
                )
                decision = "executed"
            elif existing_action.status == "unknown":
                response = (
                    "Your scheduling request could not be verified. "
                    "Please contact support to avoid a duplicate booking."
                )
                decision = "reconciliation_required"
            else:
                response = (
                    "A scheduling request already exists. "
                    "Please contact support for its current status."
                )
                decision = "processing"

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision=decision,
                action=existing_action,
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent="reattempt",
                confidence=1.0,
                decision=decision,
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        response = (
            "Your delivery reattempt has been successfully scheduled for "
            f"{attempt_date.isoformat()}, {slot}."
        )

        await self._save_agent_response(
            conversation,
            context,
            response,
            decision="executed",
            action=action,
        )

        return AgentMessageResponse(
            conversation_id=conversation.id,
            intent="reattempt",
            confidence=1.0,
            decision="confirmed",
            response_message=response,
            missing_fields=[],
            requires_customer_confirmation=False,
        )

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

        pending = agent_context.get("pending_confirmation")

        if pending and (
            classify_confirmation(message) is None
            and CHANGE_REQUEST.search(message)
        ):
            # Drop the old proposal and read this message as an updated request.
            agent_context.pop("pending_confirmation")
            pending = None

        if pending:
            return await self._process_pending_confirmation(
                shipment=shipment,
                conversation=conversation,
                message=message,
                context=context,
                tms_api_key=tms_api_key,
            )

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

        if (
            decision.decision == DecisionType.ASK_CONFIRMATION
            and intent_result.intent.value == "reattempt"
        ):
            problem = reattempt_problem(
                collected_fields["requested_date"],
                collected_fields["requested_slot"],
            )

            if problem:
                field, question = problem
                collected_fields.pop(field)
                decision = decision.model_copy(update={
                    "decision": DecisionType.ASK_DETAILS,
                    "response_message": question,
                    "missing_fields": [field],
                    "requires_customer_confirmation": False,
                })

        response_message = decision.response_message

        if decision.decision.value == "ask_confirmation":
            new_context = {
                **agent_context,
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "pending_confirmation": {
                    "intent": intent_result.intent.value,
                    "collected_fields": collected_fields.copy(),
                },
                "last_decision": "ask_confirmation",
            }

        elif decision.decision.value == "ask_details":
            new_context = {
                **agent_context,
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "last_decision": "ask_details",
            }

        else:
            new_context = {
                key: value
                for key, value in agent_context.items()
                if key not in {
                    "pending_confirmation",
                    "pending_intent",
                    "collected_fields",
                }
            }
            new_context["last_decision"] = decision.decision.value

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