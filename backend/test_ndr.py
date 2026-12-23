import asyncio

from app.integrations.tms.client import TMSClient
from app.integrations.tms.ndr import TMSNDRService


async def main():
    async with TMSClient() as client:
        ndr_service = TMSNDRService(client)

        ndrs = await ndr_service.get_ndrs(
            status="open",
            per_page=50,
        )

        print("NDR retrieval successful!")
        print("Total records fetched:", len(ndrs))

        if ndrs:
            print("Fields in first NDR:", list(ndrs[0].keys()))


if __name__ == "__main__":
    asyncio.run(main())