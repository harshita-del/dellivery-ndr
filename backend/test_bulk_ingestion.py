
import asyncio

from app.db.session import AsyncSessionFactory
from app.integrations.tms.client import TMSClient
from app.services.ndr_ingestion import NDRIngestionService


async def main():
    print("1. Fetching NDR events from TMS...")

    async with TMSClient() as client:
        response = await client.request(
            "GET",
            "/v1/ndr",
            params={
                "status": "open",
                "page": 1,
                "per_page": 10,
            },
        )

    # Adjust this if your TMS response uses a different key.
    payloads = response.get("data", response.get("ndrs", []))

    if isinstance(payloads, dict):
        payloads = payloads.get("items", [])

    print(f"Fetched {len(payloads)} events.")

    print("\n2. Ingesting events into database...")

    async with AsyncSessionFactory() as db:
        service = NDRIngestionService(db)
        result = await service.ingest_many(payloads)

    print("\n3. Bulk ingestion results:")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
