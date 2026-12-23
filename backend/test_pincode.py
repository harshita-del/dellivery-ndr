
import asyncio

from app.integrations.tms.client import TMSClient
from app.integrations.tms.pincode import TMSPincodeService


async def main():
    async with TMSClient() as client:
        service = TMSPincodeService(client)

        # Test pincode: Noida
        pincode = "201301"

        print("Checking pincode serviceability...", flush=True)

        result = await service.check_serviceability(pincode)

        print("Pincode check successful!")
        print("Response fields:", list(result.keys()))

        print(
            "Serviceability result:",
            result.get("serviceable", "Field not present")
        )


if __name__ == "__main__":
    asyncio.run(main())
