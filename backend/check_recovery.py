import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionFactory
from app.models import RecoveryAction


async def main():
    async with AsyncSessionFactory() as db:
        result = await db.execute(
            select(RecoveryAction).where(
                RecoveryAction.idempotency_key
                == "optout-65100167-20261224"
            )
        )

        action = result.scalar_one_or_none()

        if action:
            print("ID:", action.id)
            print("Action type:", action.action_type)
            print("Status:", action.status)
            print("Idempotency key:", action.idempotency_key)
        else:
            print("No matching action found.")


asyncio.run(main())