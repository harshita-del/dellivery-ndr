
import asyncio

from app.integrations.tms.client import TMSClient
from app.integrations.tms.shipment import TMSShipmentService


AWB = "DLVS77BF3CA4"


async def main():
    async with TMSClient() as client:
        service = TMSShipmentService(client)

        print("Fetching shipment state...")
        shipment = await service.get_shipment(AWB)

        print("\nShipment details:")
        print("AWB:", shipment.get("awb"))
        print("Status:", shipment.get("status"))
        print("Payment mode:", shipment.get("payment_mode"))
        print("Opted out:", shipment.get("opted_out"))
        print("Next attempt:", shipment.get("next_attempt"))
        print("Timeline entries:", len(shipment.get("timeline", [])))


if __name__ == "__main__":
    asyncio.run(main())
