import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.api_schema import (
    AgentMessageRequest,
    AgentMessageResponse,
)
from app.core.config import settings
from app.db.session import get_db
from app.services.shipment_retrieval import ShipmentRetrievalService
from app.services.conversation_service import ConversationService
from app.services.agent_message_service import AgentMessageService
from app.services.recovery.exceptions import (
    RecoveryConflictError,
    ShipmentNotFoundError,
)

router = APIRouter(prefix="/agent", tags=["Agent"])
logger = logging.getLogger(__name__)


@router.post("/message", response_model=AgentMessageResponse)
async def handle_message(
    request: AgentMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        shipment = await ShipmentRetrievalService(db).get_shipment(
            brand_slug=request.brand_slug,
            awb=request.awb,
        )

        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail="Shipment not found.",
            )

        conversation = (
            await ConversationService(db).get_or_create_conversation(
                shipment_id=shipment.id,
                channel=request.channel,
            )
        )

        service = AgentMessageService(db)

        return await service.process(
            shipment=shipment,
            conversation=conversation,
            message=request.message,
            tms_api_key=settings.TMS_API_KEY,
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
        logger.exception("Agent message failed")
        raise HTTPException(
            status_code=500,
            detail="Something went wrong on our side. Please try again in a moment.",
        ) from exc