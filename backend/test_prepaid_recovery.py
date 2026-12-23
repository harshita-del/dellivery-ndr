
import asyncio

from app.integrations.tms.client import TMSClient
from app.integrations.tms.shipment import TMSShipmentService
from app.integrations.tms.recovery import TMSRecoveryService


AWB = "DLVS77BF3CA4"


async def main():
    async with TMSClient() as client:
        shipment_service = TMSShipmentService(client)
        recovery_service = TMSRecoveryService(client)

        print("1. Fetching current shipment...")
        shipment = await shipment_service.get_shipment(AWB)

        print("Current payment mode:", shipment.get("payment_mode"))

        if shipment.get("payment_mode") == "prepaid":
            print("Already prepaid. No update needed.")
            return

        print("\n2. Converting shipment to prepaid...")

        result = await recovery_service.convert_to_prepaid(
            awb=AWB,
            idempotency_key=f"ndr-prepaid-{AWB}",
        )

        print("Conversion accepted!")
        print("Response type:", type(result).__name__)

        print("\n3. Verifying TMS...")
        updated = await shipment_service.get_shipment(AWB)

        print("Updated payment mode:", updated.get("payment_mode"))
        print("Timeline entries:", len(updated.get("timeline", [])))

        print("\nPrepaid recovery test completed!")


if __name__ == "__main__":
    asyncio.run(main())
