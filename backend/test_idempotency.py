
import asyncio
from datetime import date

from app.integrations.tms.client import TMSClient
from app.integrations.tms.shipment import TMSShipmentService
from app.integrations.tms.recovery import TMSRecoveryService


AWB = "DLVS77BF3CA4"
IDEMPOTENCY_KEY = f"ndr-reattempt-{AWB}"


async def main():
    async with TMSClient() as client:
        shipment_service = TMSShipmentService(client)
        recovery_service = TMSRecoveryService(client)

        print("1. Checking shipment before retry...")
        before = await shipment_service.get_shipment(AWB)
        timeline_before = len(before.get("timeline", []))

        print("Timeline entries before:", timeline_before)

        print("2. Repeating the exact same request with the same key...")

        result = await recovery_service.schedule_reattempt(
            awb=AWB,
            attempt_date=date(2026, 12, 24),
            slot="afternoon",
            note="Customer confirmed availability for reattempt.",
            idempotency_key=IDEMPOTENCY_KEY,
        )

        print("Retry response type:", type(result).__name__)

        print("3. Verifying shipment after retry...")
        after = await shipment_service.get_shipment(AWB)
        timeline_after = len(after.get("timeline", []))

        print("Timeline entries after:", timeline_after)
        print("Next attempt:", after.get("next_attempt"))

        if timeline_after == timeline_before:
            print("SUCCESS: No duplicate timeline entry created.")
        else:
            print("CHECK: Timeline changed. Inspect the new entries.")

        print("Idempotency test completed!")


if __name__ == "__main__":
    asyncio.run(main())
