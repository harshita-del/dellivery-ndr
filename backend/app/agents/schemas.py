from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class CustomerIntent(str, Enum):
    REATTEMPT = "reattempt"
    ADDRESS_UPDATE = "address_update"
    PREPAID_CONVERSION = "prepaid_conversion"
    CANCEL_ORDER = "cancel_order"
    OPT_OUT = "opt_out"
    TRACK_ORDER = "track_order"
    HUMAN_SUPPORT = "human_support"
    UNKNOWN = "unknown"


class IntentResult(BaseModel):
    intent: CustomerIntent = CustomerIntent.UNKNOWN

    confidence: float = Field(ge=0.0, le=1.0)

    requested_date: Optional[str] = None
    requested_slot: Optional[str] = None
    
    new_address: Optional[str] = None
    new_landmark: Optional[str] = None
    new_city: Optional[str] = None
    new_pincode: Optional[str] = None
    customer_message: str
    requires_confirmation: bool = True