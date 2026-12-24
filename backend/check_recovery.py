import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionFactory
from app.models import RecoveryAction, Shipment


async def main():
    async with AsyncSessionFactory() as db:
        result = await db.execute(
            select(RecoveryAction, Shipment)
            .join(Shipment, RecoveryAction.shipment_id == Shipment.id)
            .where(
                RecoveryAction.idempotency_key
                == "optout-65100167-20261224"
            )
        )

        row = result.one_or_none()

        if row:
            action, shipment = row
            print("Action ID:", action.id)
            print("Action type:", action.action_type)
            print("Action status:", action.status)
            print("Database shipment AWB:", shipment.awb)
            print("TMS response:", action.action_payload)
        else:
            print("No matching action found.")


asyncio.run(main())