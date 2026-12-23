
from pydantic import BaseModel, ConfigDict, Field


class NDRIngestRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    ndr_id: str = Field(min_length=1)
    awb: str = Field(min_length=1)
    brand: str = Field(min_length=1)
    reason_code: str = Field(min_length=1)

    customer: dict = Field(default_factory=dict)
    address: dict = Field(default_factory=dict)

    payment_mode: str = "UNKNOWN"
    cod_amount: float = 0
    attempt_no: int = 1
    attempted_at: str | None = None

class NDRBulkIngestRequest(BaseModel):
    events: list[NDRIngestRequest] = Field(min_length=1)