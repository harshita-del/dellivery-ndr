
import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.integrations.tms.client import TMSClient
from app.integrations.tms.recovery import TMSRecoveryService


async def main():
    async with TMSClient() as client:
        recovery = TMSRecoveryService(client)

        print("1. Recovery service initialized successfully!")

        invalid_date = (
            datetime.now(ZoneInfo("Asia/Kolkata")).date()
            + timedelta(days=10)
        )

        try:
            await recovery.schedule_reattempt(
                awb="TEST_AWB",
                attempt_date=invalid_date,
                slot="morning",
                note="Testing date validation",
                idempotency_key="test-invalid-date",
            )

        except ValueError as error:
            print("2. Date validation working!")
            print("Validation message:", error)

        print("3. Recovery validation test completed!")


if __name__ == "__main__":
    asyncio.run(main())
