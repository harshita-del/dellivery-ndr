from pydantic import BaseModel, Field


class AgentMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AgentMessageResponse(BaseModel):
    intent: str
    confidence: float
    decision: str
    response_message: str
    missing_fields: list[str]
    requires_customer_confirmation: bool