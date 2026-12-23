
import asyncio
from datetime import date

from app.integrations.tms.client import TMSClient
from app.integrations.tms.recovery import TMSRecoveryService


AWB = "DLVS77BF3CA4"


async def main():
    async with TMSClient() as client:
        recovery = TMSRecoveryService(client)

        print("1. Testing duplicate reattempt protection...")

        try:
            await recovery.schedule_reattempt(
                awb=AWB,
                attempt_date=date(2026, 12, 24),
                slot="afternoon",
                note="Testing eligibility protection.",
                idempotency_key=f"guardrail-reattempt-{AWB}",
            )
            print("ERROR: Reattempt was not blocked.")

        except ValueError as exc:
            print("Blocked correctly:", exc)

        print("\n2. Testing duplicate prepaid protection...")

        try:
            await recovery.convert_to_prepaid(
                awb=AWB,
                idempotency_key=f"guardrail-prepaid-{AWB}",
            )
            print("ERROR: Prepaid conversion was not blocked.")

        except ValueError as exc:
            print("Blocked correctly:", exc)

        print("\nGuardrail tests completed!")


if __name__ == "__main__":
    asyncio.run(main())
