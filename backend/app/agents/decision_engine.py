
from app.agents.schemas import CustomerIntent, IntentResult
from app.agents.decision_schema import AgentDecision, DecisionType


AFFIRMATIVE_RESPONSES = {
    "yes",
    "yes please",
    "yes, please",
    "yes, please schedule it",
    "yes please schedule it",
    "yes, confirm",
    "yes confirm",
    "yes, confirm it",
    "yes confirm it",
    "yes, please confirm",
    "yes please confirm",
    "yes, confirm reattempt",
    "yes confirm reattempt",
    "yes, do it",
    "yes do it",
    "yeah",
    "sure",
    "okay",
    "confirm it"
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
    "no, thanks",
    "don't",
    "do not",
    "cancel",
    "not now",
}


def evaluate_intent(
    result: IntentResult,
    context: dict | None = None,
    message: str | None = None,
) -> AgentDecision:

    context = context or {}

    customer_message = (
        (message or result.customer_message)
        .strip()
        .lower()
        .rstrip(".,!?")
    )

    pending_confirmation = context.get("pending_confirmation")

    # Accept approval only when a pending confirmation exists.
    if pending_confirmation:
        if customer_message in AFFIRMATIVE_RESPONSES:
            return AgentDecision(
                decision=DecisionType.CONFIRMED,
                response_message=(
                    "Your confirmation has been received. "
                    "I'll process your request."
                ),
                requires_customer_confirmation=False,
            )

        if customer_message in NEGATIVE_RESPONSES:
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

    # Delivery reattempt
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

    # Address update
    if result.intent == CustomerIntent.ADDRESS_UPDATE:

        if not result.new_address or not result.new_pincode:
            return AgentDecision(
                decision=DecisionType.ASK_DETAILS,
                response_message=(
                    "Please share your complete new address "
                    "and 6-digit pincode."
                ),
                missing_fields=[
                    "new_address",
                    "new_pincode",
                ],
                requires_customer_confirmation=False,
            )

        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message=(
                "Would you like us to update your delivery address?"
            ),
            requires_customer_confirmation=True,
        )

    # Prepaid conversion
    if result.intent == CustomerIntent.PREPAID_CONVERSION:
        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message=(
                "Would you like to convert this order "
                "from cash on delivery to prepaid?"
            ),
            requires_customer_confirmation=True,
        )

    # Cancellation and opt-out
    if result.intent in {
        CustomerIntent.CANCEL_ORDER,
        CustomerIntent.OPT_OUT,
    }:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message=(
                "I'll connect you with our support team "
                "to help with this request."
            ),
            requires_customer_confirmation=False,
        )

    # Tracking
    if result.intent == CustomerIntent.TRACK_ORDER:
        return AgentDecision(
            decision=DecisionType.EXECUTE,
            response_message=(
                "I'll check the latest status of your shipment."
            ),
            requires_customer_confirmation=False,
        )

    # Human support
    if result.intent == CustomerIntent.HUMAN_SUPPORT:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message=(
                "I'll connect you with our support team."
            ),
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
