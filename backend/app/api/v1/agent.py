
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from datetime import date

from app.integrations.tms.client import TMSClient
from app.services.recovery.service import RecoveryService
from app.services.recovery.exceptions import (
    RecoveryConflictError,
    ShipmentNotFoundError,
)

from app.agents.api_schema import (
    AgentMessageRequest,
    AgentMessageResponse,
)
from app.agents.orchestrator import process_message
from app.db.session import get_db
from app.services.shipment_retrieval import ShipmentRetrievalService
from app.services.conversation_service import ConversationService


router = APIRouter(prefix="/agent", tags=["Agent"])


@router.post("/message", response_model=AgentMessageResponse)
async def handle_message(
    request: AgentMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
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

        conversation_service = ConversationService(db)

        conversation = (
            await conversation_service.get_or_create_conversation(
                shipment_id=shipment.id,
                channel=request.channel,
            )
        )

        await conversation_service.add_message(
            conversation_id=conversation.id,
            sender="customer",
            content=request.message,
        )

        context = conversation.context or {}

        result = await run_in_threadpool(
            process_message,
            request.message,
            context,
        )

        intent_result = result.intent_result
        decision = result.decision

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
            # Preserve the approved action details.
            # Execution will be added in the next step.
            new_context = context

        elif decision.decision.value == "ask_details":
            new_context = {
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "last_decision": "ask_details",
            }

        else:
            new_context = {}

        await conversation_service.update_context(
            conversation,
            new_context,
        )

        await conversation_service.add_message(
            conversation_id=conversation.id,
            sender="agent",
            content=decision.response_message,
        )

        await db.commit()

        return AgentMessageResponse(
            conversation_id=conversation.id,
            intent=intent_result.intent.value,
            confidence=intent_result.confidence,
            decision=decision.decision.value,
            response_message=decision.response_message,
            missing_fields=decision.missing_fields,
            requires_customer_confirmation=(
                decision.requires_customer_confirmation
            ),
        )

    except HTTPException:
        await db.rollback()
        raise

    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"{type(exc).__name__}: {str(exc)}",
        ) from exc
