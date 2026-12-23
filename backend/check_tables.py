import asyncio
from sqlalchemy import inspect
from app.db.session import engine


async def main():
    async with engine.connect() as connection:
        tables = await connection.run_sync(
            lambda conn: inspect(conn).get_table_names()
        )

        print("Tables created:")
        for table in tables:
            print("-", table)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())