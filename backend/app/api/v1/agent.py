
from datetime import date

from sqlalchemy import select
from app.models.recovery_action import RecoveryAction

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.agents.api_schema import (
    AgentMessageRequest,
    AgentMessageResponse,
)
from app.agents.decision_engine import AFFIRMATIVE_RESPONSES
from app.agents.orchestrator import process_message
from app.db.session import get_db
from app.integrations.tms.client import TMSClient
from app.services.shipment_retrieval import ShipmentRetrievalService
from app.services.conversation_service import ConversationService
from app.services.recovery.service import RecoveryService
from app.services.recovery.exceptions import (
    RecoveryConflictError,
    ShipmentNotFoundError,
)


router = APIRouter(prefix="/agent", tags=["Agent"])


@router.post("/message", response_model=AgentMessageResponse)
async def handle_message(
    request: AgentMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        # Step 1: Retrieve shipment.
        shipment_service = ShipmentRetrievalService(db)

        shipment = await shipment_service.get_shipment(
            brand_slug=request.brand_slug,
            awb=request.awb,
        )

        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail="Shipment not found.",
            )

        # Step 2: Get or create conversation.
        conversation_service = ConversationService(db)

        conversation = (
            await conversation_service.get_or_create_conversation(
                shipment_id=shipment.id,
                channel=request.channel,
            )
        )

        # Step 3: Save customer message.
        await conversation_service.add_message(
            conversation_id=conversation.id,
            sender="customer",
            content=request.message,
        )

        context = conversation.context or {}

               # Step 4: Handle repeated confirmations using database records.
        normalized_message = (
            request.message.strip().lower().rstrip(".,!?")
        )

        if (
            normalized_message in AFFIRMATIVE_RESPONSES
            and not context.get("pending_confirmation")
        ):
            completed_result = await db.execute(
                select(RecoveryAction)
                .where(
                    RecoveryAction.shipment_id == shipment.id,
                    RecoveryAction.conversation_id == conversation.id,
                    RecoveryAction.action_type == "reattempt",
                    RecoveryAction.status == "success",
                )
                .order_by(RecoveryAction.executed_at.desc())
                .limit(1)
            )

            completed_action = completed_result.scalar_one_or_none()

            if completed_action:
                action_payload = completed_action.action_payload or {}

                scheduled_date = action_payload.get("date")
                scheduled_slot = action_payload.get("slot")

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
                    **context,
                    "last_decision": "executed",
                    "last_action_id": str(completed_action.id),
                    "last_action_status": completed_action.status,
                    "last_action_type": "reattempt",
                    "last_action_message": response_message,
                }

                await conversation_service.update_context(
                    conversation,
                    new_context,
                )

                await conversation_service.add_message(
                    conversation_id=conversation.id,
                    sender="agent",
                    content=response_message,
                )

                await db.commit()

                return AgentMessageResponse(
                    conversation_id=conversation.id,
                    intent="reattempt",
                    confidence=1.0,
                    decision="confirmed",
                    response_message=response_message,
                    missing_fields=[],
                    requires_customer_confirmation=False,
                )
        # Step 5: Process message using AI agents.
        result = await run_in_threadpool(
            process_message,
            request.message,
            context,
        )

        intent_result = result.intent_result
        decision = result.decision

        # Step 6: Collect extracted information.
        collected_fields = dict(
            context.get("collected_fields", {})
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

        # Step 7: Handle confirmation request.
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

        # Step 8: Execute customer-confirmed action.
        elif decision.decision.value == "confirmed":

            # Do not execute an already completed action again.
            if context.get("last_decision") == "executed":
                response_message = context.get(
                    "last_action_message",
                    "Your delivery reattempt has already been successfully scheduled.",
                )
                new_context = dict(context)

            else:
                pending = context.get("pending_confirmation")

                if not pending:
                    raise HTTPException(
                        status_code=400,
                        detail="No pending confirmation found.",
                    )

                if pending.get("intent") != "reattempt":
                    raise HTTPException(
                        status_code=400,
                        detail="This confirmed action is not supported yet.",
                    )

                approved_fields = pending.get(
                    "collected_fields",
                    {},
                )

                requested_date = approved_fields.get(
                    "requested_date"
                )

                requested_slot = approved_fields.get(
                    "requested_slot"
                )

                if not requested_date or not requested_slot:
                    raise HTTPException(
                        status_code=400,
                        detail="Approved delivery date or slot is missing.",
                    )

                try:
                    attempt_date = date.fromisoformat(
                        requested_date
                    )
                except (ValueError, TypeError) as exc:
                    raise HTTPException(
                        status_code=400,
                        detail="Approved delivery date must use YYYY-MM-DD format.",
                    ) from exc

                # Stable key prevents duplicate execution.
                idempotency_key = (
                    f"agent-reattempt-{conversation.id}"
                )

                async with TMSClient() as client:
                    recovery_service = RecoveryService(
                        db,
                        client,
                    )

                    action = await recovery_service.schedule_reattempt(
                        brand_slug=request.brand_slug,
                        awb=request.awb,
                        attempt_date=attempt_date,
                        slot=requested_slot,
                        note=(
                            "Customer-confirmed delivery reattempt "
                            "via agent"
                        ),
                        idempotency_key=idempotency_key,
                        conversation_id=conversation.id,
                    )

                response_message = (
                    f"Your delivery reattempt has been successfully "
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

        # Step 9: Ask customer for missing information.
        elif decision.decision.value == "ask_details":
            new_context = {
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "last_decision": "ask_details",
            }

        # Step 10: Handle other intents.
        else:
            new_context = {}

        # Step 11: Update conversation context.
        await conversation_service.update_context(
            conversation,
            new_context,
        )

        # Step 12: Save agent response.
        await conversation_service.add_message(
            conversation_id=conversation.id,
            sender="agent",
            content=response_message,
        )

        await db.commit()

        # Step 13: Return API response.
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

    except HTTPException:
        await db.rollback()
        raise

    except RecoveryConflictError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except ShipmentNotFoundError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"{type(exc).__name__}: {str(exc)}",
        ) from exc
