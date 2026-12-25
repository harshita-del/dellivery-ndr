
from pydantic import BaseModel

from app.agents.classifier import classify_message
from app.agents.decision_engine import evaluate_intent
from app.agents.schemas import IntentResult
from app.agents.decision_schema import AgentDecision


class AgentRunResult(BaseModel):
    intent_result: IntentResult
    decision: AgentDecision


def process_message(
    message: str,
    context: dict | None = None,
) -> AgentRunResult:

    intent_result = classify_message(
        message,
        context=context,
    )

    decision = evaluate_intent(
        intent_result,
        context=context,
        message=message,
    )

    return AgentRunResult(
        intent_result=intent_result,
        decision=decision,
    )

