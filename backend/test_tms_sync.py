
import asyncio

from app.db.session import AsyncSessionFactory
from app.integrations.tms.client import TMSClient
from app.services.ndr_ingestion import NDRIngestionService


async def main():
    print("Starting TMS-to-database sync...")

    async with TMSClient() as client:
        async with AsyncSessionFactory() as db:
            service = NDRIngestionService(db)

            result = await service.sync_from_tms(
                client=client,
                status="open",
                per_page=10,
            )

    print("\nSync completed!")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
