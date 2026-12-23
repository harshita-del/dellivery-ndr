import asyncio

from app.integrations.tms.client import TMSClient


async def main():
    async with TMSClient() as tms:
        result = await tms.request(
            "GET",
            "/v1/ndr",
            params={
                "status": "open",
                "page": 1,
                "per_page": 5,
            },
        )

        print("TMS connection successful!")

        if isinstance(result, dict):
            print("Response fields:", list(result.keys()))
        elif isinstance(result, list):
            print("Records received:", len(result))
        else:
            print("Response type:", type(result).__name__)


if __name__ == "__main__":
    asyncio.run(main())