
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.agents.eval_schema import (
    EvalConversationRequest,
    EvalConversationResponse,
    EvalMessageRequest,
    EvalMessageResponse,
)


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
    raise HTTPException(
        status_code=501,
        detail="Evaluation conversation initialization is not implemented yet.",
    )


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
