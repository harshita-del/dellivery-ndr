
from typing import Any


class RecoveryEligibility:
    @staticmethod
    def check(
        shipment: dict[str, Any],
        action: str,
    ) -> tuple[bool, str]:

        status = str(shipment.get("status", "")).upper()
        payment_mode = str(
            shipment.get("payment_mode", "")
        ).upper()

        opted_out = shipment.get("opted_out", False)
        next_attempt = shipment.get("next_attempt")

        if opted_out:
            return False, "Customer has opted out."

        if status in {"DELIVERED", "RTO", "CANCELLED"}:
            return False, "Shipment is no longer eligible for recovery."

        if action == "reattempt":
            if next_attempt:
                return False, "A delivery reattempt is already scheduled."

        elif action == "address":
            if status == "DELIVERED":
                return False, "Delivered shipments cannot be updated."

        elif action == "prepaid":
            if payment_mode in {"PREPAID", "PREPAID_PENDING"}:
                return False, "Prepaid conversion is already completed or pending."

        else:
            return False, "Unknown recovery action."

        return True, "Shipment is eligible for this action."
