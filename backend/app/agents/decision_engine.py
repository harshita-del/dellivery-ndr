from app.agents.schemas import CustomerIntent, IntentResult
from app.agents.decision_schema import AgentDecision, DecisionType


def evaluate_intent(result: IntentResult) -> AgentDecision:

    if result.confidence < 0.65:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message="I'm not fully sure I understood. Let me connect you with our support team."
        )

    if result.intent == CustomerIntent.REATTEMPT:
        if not result.requested_date or not result.requested_slot:
            return AgentDecision(
                decision=DecisionType.ASK_DETAILS,
                response_message="When would you prefer your delivery?",
                missing_fields=["requested_date", "requested_slot"]
            )

        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message=f"Would you like us to schedule delivery for {result.requested_date}, {result.requested_slot}?"
        )

    if result.intent == CustomerIntent.ADDRESS_UPDATE:
        if not result.new_address or not result.new_pincode:
            return AgentDecision(
                decision=DecisionType.ASK_DETAILS,
                response_message="Please share your complete new address and 6-digit pincode.",
                missing_fields=["new_address", "new_pincode"]
            )

        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message="Would you like us to update your delivery address?"
        )

    if result.intent == CustomerIntent.PREPAID_CONVERSION:
        return AgentDecision(
            decision=DecisionType.ASK_CONFIRMATION,
            response_message="Would you like to convert this order from cash on delivery to prepaid?"
        )

    if result.intent in {
        CustomerIntent.CANCEL_ORDER,
        CustomerIntent.OPT_OUT,
    }:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message="I'll connect you with our support team to help with this request."
        )

    if result.intent == CustomerIntent.TRACK_ORDER:
        return AgentDecision(
            decision=DecisionType.EXECUTE,
            response_message="I'll check the latest status of your shipment.",
            requires_customer_confirmation=False
        )

    if result.intent == CustomerIntent.HUMAN_SUPPORT:
        return AgentDecision(
            decision=DecisionType.HUMAN_HANDOFF,
            response_message="I'll connect you with our support team."
        )

    return AgentDecision(
        decision=DecisionType.NO_ACTION,
        response_message="I'm here to help with your delivery. Could you tell me what you need assistance with?"
    )