from fastapi import APIRouter

from app.agents.api_schema import (
    AgentMessageRequest,
    AgentMessageResponse,
)
from app.agents.orchestrator import process_message

router = APIRouter(prefix="/agent", tags=["Agent"])


@router.post("/message", response_model=AgentMessageResponse)
def handle_message(request: AgentMessageRequest):
    result = process_message(request.message)

    return AgentMessageResponse(
        intent=result.intent_result.intent.value,
        confidence=result.intent_result.confidence,
        decision=result.decision.decision.value,
        response_message=result.decision.response_message,
        missing_fields=result.decision.missing_fields,
        requires_customer_confirmation=(
            result.decision.requires_customer_confirmation
        ),
    )