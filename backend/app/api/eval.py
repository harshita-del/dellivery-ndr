
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.eval_crypto import (
    encrypt_tms_api_key,
    decrypt_tms_api_key,
)
from app.db.session import get_db
from app.agents.eval_schema import (
    EvalConversationRequest,
    EvalConversationResponse,
    EvalMessageRequest,
    EvalMessageResponse,
)
from app.integrations.tms.client import TMSClient
from app.integrations.tms.ndr import TMSNDRService
from app.models import Shipment
from app.models.conversation import Conversation
from app.services.ndr_ingestion import NDRIngestionService
from app.services.shipment_retrieval import ShipmentRetrievalService
from app.services.conversation_service import ConversationService
from app.services.agent_message_service import AgentMessageService
from app.services.recovery.exceptions import RecoveryConflictError


router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


def require_eval_enabled():
    if not settings.EVAL_ENABLED:
        raise HTTPException(
            status_code=404,
            detail="Evaluation endpoints are disabled.",
        )


@router.post(
    "/conversations",
    response_model=EvalConversationResponse,
    dependencies=[Depends(require_eval_enabled)],
)
async def start_eval_conversation(
    request: EvalConversationRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        awb = request.awb.strip()

        async with TMSClient(api_key=request.tms_api_key) as client:
            tms_service = TMSNDRService(client)
            ndr_records = await tms_service.get_ndrs(
                status="open",
                per_page=50,
                awb=awb,
            )

        matching_records = [
            record for record in ndr_records
            if record.get("awb") == awb
        ]

        if not matching_records:
            raise HTTPException(
                status_code=404,
                detail="No open NDR found for this AWB.",
            )

        latest_ndr = max(
            matching_records,
            key=lambda record: (
                record.get("attempt_no", 0),
                record.get("attempted_at", ""),
            ),
        )

        ingestion_service = NDRIngestionService(db)
        await ingestion_service.ingest(latest_ndr)

        brand_slug = ingestion_service._create_slug(
            str(latest_ndr["brand"])
        )

        shipment = await ShipmentRetrievalService(db).get_shipment(
            brand_slug=brand_slug,
            awb=awb,
        )

        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail="Shipment could not be retrieved after ingestion.",
            )

        conversation_service = ConversationService(db)

        conversation = (
            await conversation_service.get_or_create_conversation(
                shipment_id=shipment.id,
                channel="web_chat",
            )
        )

        context = dict(conversation.context or {})
        context["encrypted_tms_api_key"] = encrypt_tms_api_key(
            request.tms_api_key
        )

        await conversation_service.update_context(
            conversation,
            context,
        )

        reason = str(
            latest_ndr.get("reason_code", "delivery issue")
        ).replace("_", " ").lower()

        greeting = (
            f"Hi! We couldn't complete your delivery because of "
            f"{reason}. Would you like us to arrange another "
            f"delivery attempt?"
        )

        await conversation_service.add_message(
            conversation_id=conversation.id,
            sender="agent",
            content=greeting,
        )

        await db.commit()

        return EvalConversationResponse(
            conversation_id=conversation.id,
            messages=[{"text": greeting}],
        )

    except HTTPException:
        await db.rollback()
        raise

    except Exception as exc:
        await db.rollback()
        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to start evaluation conversation: "
                f"{type(exc).__name__}"
            ),
        ) from exc


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=EvalMessageResponse,
    dependencies=[Depends(require_eval_enabled)],
)
async def send_eval_message(
    conversation_id: UUID,
    request: EvalMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        # 1. Retrieve the exact evaluation conversation.
        conversation = await db.get(
            Conversation,
            conversation_id,
        )

        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="Evaluation conversation not found.",
            )

        if conversation.status != "active":
            raise HTTPException(
                status_code=409,
                detail="This conversation is no longer active.",
            )

        # 2. Decrypt the evaluator's TMS credential.
        context = dict(conversation.context or {})
        encrypted_key = context.get("encrypted_tms_api_key")

        if not encrypted_key:
            raise HTTPException(
                status_code=400,
                detail="Evaluation TMS credentials are unavailable.",
            )

        tms_api_key = decrypt_tms_api_key(encrypted_key)

        # 3. Retrieve the shipment and its brand.
        shipment_query = (
            select(Shipment)
            .where(Shipment.id == conversation.shipment_id)
            .options(selectinload(Shipment.brand))
        )

        result = await db.execute(shipment_query)
        shipment = result.scalar_one_or_none()

        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail="Shipment associated with conversation not found.",
            )

        # 4. Process the customer message using the shared agent.
        agent_service = AgentMessageService(db)

        agent_response = await agent_service.process(
            shipment=shipment,
            conversation=conversation,
            message=request.text,
            tms_api_key=tms_api_key,
        )

        # 5. Return the evaluator's expected response format.
        return EvalMessageResponse(
            messages=[
                {"text": agent_response.response_message}
            ]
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
            detail=f"Evaluation message failed: {type(exc).__name__}",
        ) from exc
