

import re

from app.agents.schemas import CustomerIntent, IntentResult
from app.agents.decision_schema import AgentDecision, DecisionType


def normalize_confirmation(message: str) -> str:
    """Normalize punctuation and whitespace for confirmation matching."""
    return " ".join(
        re.sub(r"[^a-z0-9\s]", " ", message.lower()).split()
    )


def classify_confirmation(message: str) -> bool | None:
    """
    Return True for a clear affirmative, False for a clear negative,
    and None when the message is ambiguous.
    """
    normalized = normalize_confirmation(message)

    affirmative = {
        "yes",
        "yes please",
        "yes please schedule it",
        "yes i confirm",
        "yes i confirm please schedule it",
        "yes confirm",
        "yes confirm it",
        "yes please confirm",
        "yes please confirm it",
        "yeah",
        "yeah please",
        "yep",
        "yep please",
        "sure",
        "sure please",
        "okay",
        "ok",
        "confirm",
        "confirmed",
        "please do",
        "go ahead",
        "go ahead please",
        "proceed",
        "do it",
        "please schedule it",
    }

    negative = {
        "no",
        "no thanks",
        "no thank you",
        "no please dont",
        "dont",
        "do not",
        "cancel",
        "not now",
        "stop",
    }

    if normalized in affirmative:
        return True

    if normalized in negative:
        return False

    return None


AFFIRMATIVE_RESPONSES = {
    "yes",
    "yes please",
    "yes please schedule it",
    "yes i confirm",
    "yes i confirm please schedule it",
    "yes confirm",
    "yes confirm it",
    "yes please confirm",
    "yeah",
    "yep",
    "sure",
    "okay",
    "ok",
    "confirm",
    "confirmed",
    "please do",
    "go ahead",
    "proceed",
}

NEGATIVE_RESPONSES = {
    "no",
    "no thanks",
    "no thank you",
    "dont",
    "do not",
    "cancel",
    "not now",
    "stop",
}


def evaluate_intent(
    result: IntentResult,
    context: dict | None = None,
    message: str | None = None,
) -> AgentDecision:

    context = context or {}
    customer_message = normalize_confirmation(
        message or result.customer_message
    )

    pending_confirmation = context.get("pending_confirmation")

    if pending_confirmation:
        confirmation = classify_confirmation(customer_message)

        if confirmation is True:
            return AgentDecision(
                decision=DecisionType.CONFIRMED,
                response_message=(
                    "Your confirmation has been received. "
                    "I'll process your request."
                ),
                requires_customer_confirmation=False,
            )

        if confirmation is False:
            return AgentDecision(
                decision=DecisionType.NO_ACTION,
                response_message=(
                    "No problem. I won't proceed with that request."
                ),
                requires_customer_confirmation=False,
            )

    if result.confidence < 0.65:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message=(
                "I'm not fully sure I understood. "
                "Let me connect you with our support team."
            ),
            requires_customer_confirmation=False,
        )

    if result.intent == CustomerIntent.REATTEMPT:
        if not result.requested_date or not result.requested_slot:
            return AgentDecision(
                decision=DecisionType.ASK_DETAILS,
                response_message="When would you prefer your delivery?",
                missing_fields=[
                    "requested_date",
                    "requested_slot",
                ],
                requires_customer_confirmation=False,
            )

        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message=(
                f"Would you like us to schedule delivery for "
                f"{result.requested_date}, {result.requested_slot}?"
            ),
            requires_customer_confirmation=True,
        )

    if result.intent == CustomerIntent.ADDRESS_UPDATE:
        if not result.new_address or not result.new_pincode:
            return AgentDecision(
                decision=DecisionType.ASK_DETAILS,
                response_message=(
                    "Please share your complete new address "
                    "and 6-digit pincode."
                ),
                missing_fields=["new_address", "new_pincode"],
                requires_customer_confirmation=False,
            )

        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message="Would you like us to update your delivery address?",
            requires_customer_confirmation=True,
        )

    if result.intent == CustomerIntent.PREPAID_CONVERSION:
        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message=(
                "Would you like to convert this order "
                "from cash on delivery to prepaid?"
            ),
            requires_customer_confirmation=True,
        )

    if result.intent in {
        CustomerIntent.CANCEL_ORDER,
        CustomerIntent.OPT_OUT,
        CustomerIntent.HUMAN_SUPPORT,
    }:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message="I'll connect you with our support team.",
            requires_customer_confirmation=False,
        )

    if result.intent == CustomerIntent.TRACK_ORDER:
        return AgentDecision(
            decision=DecisionType.EXECUTE,
            response_message="I'll check the latest status of your shipment.",
            requires_customer_confirmation=False,
        )

    return AgentDecision(
        decision=DecisionType.NO_ACTION,
        response_message=(
            "I'm here to help with your delivery. "
            "Could you tell me what you need assistance with?"
        ),
        requires_customer_confirmation=False,
    )

