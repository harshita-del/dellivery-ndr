
import asyncio

from app.integrations.tms.client import TMSClient
from app.integrations.tms.shipment import TMSShipmentService


async def main():
    async with TMSClient() as client:
        print("1. TMS client initialized", flush=True)

        # Fetch only one NDR page, not all 2,000 records.
        print("2. Fetching one NDR page...", flush=True)

        try:
            response = await asyncio.wait_for(
                client.request(
                    "GET",
                    "/v1/ndr",
                    params={
                        "status": "open",
                        "page": 1,
                        "per_page": 1,
                    },
                ),
                timeout=35,
            )
        except asyncio.TimeoutError:
            print("NDR request timed out.")
            return

        ndrs = response.get("data", [])

        if not ndrs:
            print("No open NDR records available.")
            return

        print("3. NDR fetched successfully!", flush=True)

        awb = ndrs[0]["awb"]

        shipment_service = TMSShipmentService(client)

        print("4. Fetching shipment details...", flush=True)

        try:
            shipment = await asyncio.wait_for(
                shipment_service.get_shipment(awb),
                timeout=35,
            )
        except asyncio.TimeoutError:
            print("Shipment request timed out.")
            return

        print("5. Shipment retrieved successfully!")

        print("Response fields:", list(shipment.keys()))

        timeline = shipment.get("timeline", [])
        print("Timeline entries:", len(timeline))

        print("Shipment test completed!")


if __name__ == "__main__":
    asyncio.run(main())
