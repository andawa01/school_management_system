import asyncio

from sqlalchemy import text

from app.core.database import engine


async def test_connection():
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                text(
                    """
                    SELECT
                        current_database() AS database,
                        current_user AS username,
                        version() AS postgres_version
                """
                )
            )

            row = result.mappings().one()

            print("DATABASE CONNECTION SUCCESSFUL")
            print(f"Database: {row['database']}")
            print(f"User: {row['username']}")
            print(f"PostgreSQL: {row['postgres_version']}")

    except Exception as error:
        print("DATABASE CONNECTION FAILED")
        print(f"Error: {error}")

    finally:
        await engine.dispose()


asyncio.run(test_connection())
