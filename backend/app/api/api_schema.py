
from uuid import UUID

from pydantic import BaseModel, Field


class AgentMessageRequest(BaseModel):
    brand_slug: str = Field(min_length=1, max_length=100)
    awb: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=2000)
    channel: str = Field(default="web_chat", max_length=30)


class AgentMessageResponse(BaseModel):
    conversation_id: UUID
    intent: str
    confidence: float
    decision: str
    response_message: str
    missing_fields: list[str]
    requires_customer_confirmation: bool
