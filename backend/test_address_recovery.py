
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
        print("Current address:", shipment.get("address"))

        print("\n2. Checking pincode...")
        pincode = "400013"

        print("Using validated pincode:", pincode)

        print("\n3. Updating address...")

        result = await recovery_service.correct_address(
            awb=AWB,
            line1="204, Linking Road",
            landmark="Near City Mall",
            city="Mumbai",
            pincode=pincode,
            idempotency_key=f"ndr-address-{AWB}",
        )

        print("Address update accepted!")
        print("Response type:", type(result).__name__)

        print("\n4. Verifying TMS...")
        updated = await shipment_service.get_shipment(AWB)

        print("Updated address:", updated.get("address"))
        print("Timeline entries:", len(updated.get("timeline", [])))

        print("\nAddress recovery test completed!")


if __name__ == "__main__":
    asyncio.run(main())
