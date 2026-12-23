
import asyncio

from app.integrations.tms.client import TMSClient
from app.db.session import AsyncSessionFactory
from app.services.ndr_ingestion import NDRIngestionService


async def main():
    # Fetch one real NDR event from TMS.
    async with TMSClient() as client:
        print("1. Fetching one NDR event from TMS...")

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
            print("No NDR events available.")
            return

        payload = records[0]

        print("NDR ID:", payload.get("ndr_id"))
        print("AWB:", payload.get("awb"))
        print("Brand:", payload.get("brand"))

    # Insert the event into PostgreSQL.
    async with AsyncSessionFactory() as db:
        ingestion = NDRIngestionService(db)

        print("\n2. Ingesting NDR into PostgreSQL...")

        first_result = await ingestion.ingest(payload)

        print("First ingestion result:")
        print(first_result)

        print("\n3. Ingesting the same event again...")

        second_result = await ingestion.ingest(payload)

        print("Second ingestion result:")
        print(second_result)

        if first_result["created"] and second_result["duplicate"]:
            print("\nSUCCESS: Event stored once; duplicate prevented.")
        elif first_result["duplicate"] and second_result["duplicate"]:
            print("\nSUCCESS: Event already existed; no duplicate created.")
        else:
            print("\nCHECK: Unexpected ingestion result.")

    print("\nIngestion test completed!")


if __name__ == "__main__":
    asyncio.run(main())
