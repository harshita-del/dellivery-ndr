
from app.agents import orchestrator
from app.agents.schemas import CustomerIntent, IntentResult
from app.agents.decision_schema import DecisionType


def test_orchestrator_processes_message(monkeypatch):
    mock_result = IntentResult(
        intent=CustomerIntent.REATTEMPT,
        confidence=0.95,
        requested_date="2026-12-26",
        requested_slot="afternoon",
        customer_message="Deliver tomorrow afternoon.",
        requires_confirmation=True,
    )

    monkeypatch.setattr(
        orchestrator,
        "classify_message",
        lambda message, context=None: mock_result,
    )

    result = orchestrator.process_message(
        "Deliver tomorrow afternoon.",
        context=None,
    )

    assert result.intent_result.intent == CustomerIntent.REATTEMPT
    assert result.decision.decision == DecisionType.ASK_CONFIRMATION


def test_orchestrator_requests_missing_details(monkeypatch):
    mock_result = IntentResult(
        intent=CustomerIntent.REATTEMPT,
        confidence=0.95,
        customer_message="Please deliver again.",
        requires_confirmation=True,
    )

    monkeypatch.setattr(
        orchestrator,
        "classify_message",
        lambda message, context=None: mock_result,
    )

    result = orchestrator.process_message("Please deliver again.")

    assert result.decision.decision == DecisionType.ASK_DETAILS
    assert "requested_date" in result.decision.missing_fields
