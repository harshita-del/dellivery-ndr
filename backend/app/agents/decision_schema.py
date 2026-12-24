from enum import Enum


from enum import Enum

from pydantic import BaseModel, Field


class DecisionType(str, Enum):
    EXECUTE = "execute"
    CONFIRMED = "confirmed"
    ASK_DETAILS = "ask_details"
    ASK_CONFIRMATION = "ask_confirmation"
    HUMAN_HANDOFF = "human_handoff"
    NO_ACTION = "no_action"


class AgentDecision(BaseModel):
    decision: DecisionType
    response_message: str
    missing_fields: list[str] = Field(default_factory=list)
    requires_customer_confirmation: bool = True
