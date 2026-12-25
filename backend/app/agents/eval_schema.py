from uuid import UUID

from pydantic import BaseModel, Field


class EvalConversationRequest(BaseModel):
    awb: str = Field(min_length=1, max_length=100)
    tms_api_key: str = Field(min_length=1)


class EvalMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class EvalMessageResponse(BaseModel):
    messages: list[dict[str, str]]


class EvalConversationResponse(BaseModel):
    conversation_id: UUID
    messages: list[dict[str, str]]