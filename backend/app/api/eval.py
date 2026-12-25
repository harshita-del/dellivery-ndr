
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.eval_crypto import encrypt_tms_api_key
from app.db.session import get_db
from app.agents.eval_schema import (
    EvalConversationRequest,
    EvalConversationResponse,
    EvalMessageRequest,
    EvalMessageResponse,
)
from app.integrations.tms.client import TMSClient
from app.integrations.tms.ndr import TMSNDRService
from app.services.ndr_ingestion import NDRIngestionService
from app.services.shipment_retrieval import ShipmentRetrievalService
from app.services.conversation_service import ConversationService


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
        # 1. Fetch the requested AWB's open NDR from TMS.
        async with TMSClient(api_key=request.tms_api_key) as client:
            tms_service = TMSNDRService(client)
            ndr_records = await tms_service.get_ndrs(
                status="open",
                per_page=50,
                awb=request.awb.strip(),
            )

        matching_records = [
            record
            for record in ndr_records
            if record.get("awb") == request.awb.strip()
        ]

        if not matching_records:
            raise HTTPException(
                status_code=404,
                detail="No open NDR found for this AWB.",
            )

        # 2. Select the latest NDR event.
        latest_ndr = max(
            matching_records,
            key=lambda record: (
                record.get("attempt_no", 0),
                record.get("attempted_at", ""),
            ),
        )

        # 3. Ingest the NDR into the local database.
        ingestion_service = NDRIngestionService(db)
        await ingestion_service.ingest(latest_ndr)

        brand_slug = ingestion_service._create_slug(
            str(latest_ndr["brand"])
        )

        # 4. Retrieve the locally stored shipment.
        shipment_service = ShipmentRetrievalService(db)
        shipment = await shipment_service.get_shipment(
            brand_slug=brand_slug,
            awb=request.awb.strip(),
        )

        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail="Shipment could not be retrieved after ingestion.",
            )

        # 5. Create or reuse the active conversation.
        conversation_service = ConversationService(db)

        conversation = (
            await conversation_service.get_or_create_conversation(
                shipment_id=shipment.id,
                channel="web_chat",
            )
        )

        # 6. Store the encrypted evaluator credential.
        context = dict(conversation.context or {})
        context["encrypted_tms_api_key"] = encrypt_tms_api_key(
            request.tms_api_key
        )

        await conversation_service.update_context(
            conversation,
            context,
        )

        # 7. Generate the initial customer greeting.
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
            detail=f"Unable to start evaluation conversation: {type(exc).__name__}",
        ) from exc


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=EvalMessageResponse,
    dependencies=[Depends(require_eval_enabled)],
)
async def send_eval_message(
    conversation_id: str,
    request: EvalMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    raise HTTPException(
        status_code=501,
        detail="Evaluation message processing is not implemented yet.",
    )
