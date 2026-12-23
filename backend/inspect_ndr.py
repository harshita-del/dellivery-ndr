
import asyncio
from pprint import pprint

from app.integrations.tms.client import TMSClient


async def main():
    async with TMSClient() as client:
        print("Fetching one NDR record...")

        response = await client.request(
            "GET",
            "/v1/ndr",
            params={
                "status": "open",
                "page": 1,
                "per_page": 1,
            },
        )

        records = response.get("data", [])

        if not records:
            print("No NDR records found.")
            return

        print("\nNDR record structure:")
        pprint(records[0], sort_dicts=False)


if __name__ == "__main__":
    asyncio.run(main())
