
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.integrations.tms.client import TMSClient
from app.integrations.tms.pincode import TMSPincodeService
from app.integrations.tms.shipment import TMSShipmentService
from app.integrations.tms.eligibility import RecoveryEligibility


IST = ZoneInfo("Asia/Kolkata")


class TMSRecoveryService:
    def __init__(self, client: TMSClient):
        self.client = client
        self.pincode_service = TMSPincodeService(client)
        self.shipment_service = TMSShipmentService(client)

    async def _ensure_eligible(
        self,
        awb: str,
        action: str,
    ) -> dict[str, Any]:

        shipment = await self.shipment_service.get_shipment(awb)

        allowed, reason = RecoveryEligibility.check(
            shipment,
            action,
        )

        if not allowed:
            raise ValueError(reason)

        return shipment

    @staticmethod
    def _validate_idempotency_key(key: str) -> str:
        if not key or not key.strip():
            raise ValueError("An idempotency key is required.")

        return key.strip()

    async def schedule_reattempt(
        self,
        awb: str,
        attempt_date: date,
        slot: str,
        note: str,
        idempotency_key: str,
    ) -> Any:

        await self._ensure_eligible(awb, "reattempt")

        today = datetime.now(IST).date()
        latest_date = today + timedelta(days=3)

        if attempt_date < today or attempt_date > latest_date:
            raise ValueError(
                "Reattempt date must be today or within the next 3 days."
            )

        if attempt_date.weekday() == 6:
            raise ValueError(
                "Delivery reattempts cannot be scheduled on Sunday."
            )

        if slot not in {"morning", "afternoon", "evening"}:
            raise ValueError(
                "Slot must be morning, afternoon, or evening."
            )

        if not note or not note.strip():
            raise ValueError("A reattempt note is required.")

        return await self.client.request(
            "POST",
            f"/v1/shipments/{awb}/reattempt",
            json={
                "date": attempt_date.isoformat(),
                "slot": slot,
                "note": note.strip(),
            },
            idempotency_key=self._validate_idempotency_key(
                idempotency_key
            ),
        )

    async def correct_address(
        self,
        awb: str,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
    ) -> Any:

        await self._ensure_eligible(awb, "address")

        if not all(
            value and value.strip()
            for value in [line1, landmark, city]
        ):
            raise ValueError(
                "Address, landmark and city are required."
            )

        serviceability = await self.pincode_service.check_serviceability(
            pincode
        )

        if not serviceability.get("valid", False):
            raise ValueError("The supplied pincode is invalid.")

        if not serviceability.get("serviceable", False):
            raise ValueError(
                "Delivery is not available at this pincode."
            )

        return await self.client.request(
            "POST",
            f"/v1/shipments/{awb}/address",
            json={
                "line1": line1.strip(),
                "landmark": landmark.strip(),
                "city": city.strip(),
                "pincode": pincode.strip(),
            },
            idempotency_key=self._validate_idempotency_key(
                idempotency_key
            ),
        )

    async def convert_to_prepaid(
        self,
        awb: str,
        idempotency_key: str,
    ) -> Any:

        await self._ensure_eligible(awb, "prepaid")

        return await self.client.request(
            "POST",
            f"/v1/shipments/{awb}/payment-mode",
            json={"mode": "prepaid"},
            idempotency_key=self._validate_idempotency_key(
                idempotency_key
            ),
        )

    async def mark_rto(
        self,
        awb: str,
        reason: str,
        idempotency_key: str,
    ) -> Any:

        if not reason or not reason.strip():
            raise ValueError("An RTO reason is required.")

        return await self.client.request(
            "POST",
            f"/v1/shipments/{awb}/rto",
            json={"reason": reason.strip()},
            idempotency_key=self._validate_idempotency_key(
                idempotency_key
            ),
        )

    async def opt_out(
        self,
        awb: str,
        idempotency_key: str,
    ) -> Any:

        return await self.client.request(
            "POST",
            f"/v1/shipments/{awb}/opt-out",
            json={},
            idempotency_key=self._validate_idempotency_key(
                idempotency_key
            ),
        )
