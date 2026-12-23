from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict
from uuid import UUID

class NDRHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    external_event_id: str | None
    failure_reason: str
    attempt_number: int
    occurred_at: datetime


class ShipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    awb: str
    external_order_id: str | None
    customer_name: str | None
    customer_phone: str | None
    delivery_address: str | None
    pincode: str | None
    payment_mode: str
    cod_amount: Decimal
    status: str
    ndr_events: list[NDRHistoryResponse]
