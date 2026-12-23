
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.integrations.tms.client import TMSClient
from app.integrations.tms.shipment import TMSShipmentService
from app.integrations.tms.recovery import TMSRecoveryService


IST = ZoneInfo("Asia/Kolkata")

AWB = "DLVS77BF3CA4"


def get_valid_date():
    today = datetime.now(IST).date()

    # Choose the next non-Sunday date within the allowed window.
    for offset in range(1, 4):
        candidate = today + timedelta(days=offset)

        if candidate.weekday() != 6:
            return candidate

    raise ValueError("No valid reattempt date found.")


async def main():
    async with TMSClient() as client:
        shipment_service = TMSShipmentService(client)
        recovery_service = TMSRecoveryService(client)

        print("1. Fetching current shipment...", flush=True)

        shipment = await shipment_service.get_shipment(AWB)

        print("Current status:", shipment.get("status"))
        print("Already opted out:", shipment.get("opted_out"))
        print("Existing next attempt:", shipment.get("next_attempt"))

        if shipment.get("opted_out"):
            print("Customer has opted out. Stopping.")
            return

        if shipment.get("next_attempt"):
            print("An attempt is already scheduled. Stopping.")
            return

        attempt_date = get_valid_date()

        print("2. Scheduling delivery reattempt...", flush=True)
        print("Date:", attempt_date)
        print("Slot: afternoon")

        result = await recovery_service.schedule_reattempt(
            awb=AWB,
            attempt_date=attempt_date,
            slot="afternoon",
            note="Customer confirmed availability for reattempt.",
            idempotency_key=f"ndr-reattempt-{AWB}",
        )

        print("3. Reattempt request accepted!")
        print("Response type:", type(result).__name__)

        print("4. Verifying TMS shipment...", flush=True)

        updated_shipment = await shipment_service.get_shipment(AWB)

        print("Updated next attempt:", updated_shipment.get("next_attempt"))
        print("Updated timeline entries:",
              len(updated_shipment.get("timeline", [])))

        print("Recovery test completed!")


if __name__ == "__main__":
    asyncio.run(main())
