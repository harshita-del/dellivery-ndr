import pytest

from app.agents.schemas import CustomerIntent, IntentResult
from app.agents.decision_schema import DecisionType
from app.agents.decision_engine import evaluate_intent


def make_intent(intent, **kwargs):
    return IntentResult(
        intent=intent,
        confidence=kwargs.pop("confidence", 0.95),
        customer_message="Test customer message",
        **kwargs,
    )


def test_reattempt_missing_details():
    result = make_intent(CustomerIntent.REATTEMPT)

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.ASK_DETAILS
    assert "requested_date" in decision.missing_fields
    assert "requested_slot" in decision.missing_fields


def test_reattempt_requires_confirmation():
    result = make_intent(
        CustomerIntent.REATTEMPT,
        requested_date="2026-12-26",
        requested_slot="afternoon",
    )

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.ASK_CONFIRMATION


def test_address_update_missing_details():
    result = make_intent(CustomerIntent.ADDRESS_UPDATE)

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.ASK_DETAILS


def test_prepaid_requires_confirmation():
    result = make_intent(CustomerIntent.PREPAID_CONVERSION)

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.ASK_CONFIRMATION


def test_cancel_requires_human_handoff():
    result = make_intent(CustomerIntent.CANCEL_ORDER)

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.HUMAN_HANDOFF


def test_low_confidence_requires_handoff():
    result = make_intent(
        CustomerIntent.REATTEMPT,
        confidence=0.40,
    )

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.HUMAN_HANDOFF


def test_tracking_does_not_require_confirmation():
    result = make_intent(CustomerIntent.TRACK_ORDER)

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.EXECUTE
    assert decision.requires_customer_confirmation is False


def test_unknown_intent_no_action():
    result = make_intent(CustomerIntent.UNKNOWN)

    decision = evaluate_intent(result)

    assert decision.decision == DecisionType.NO_ACTION