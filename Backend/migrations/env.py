import asyncio

from alembic import context
from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from src.db import __all_models  # noqa: F401
from src.db.db_session import DBBase, database_url_from_env
from src.db.migrate import lock_migrations


def run_migrations(connection: Connection) -> None:
    lock_migrations(connection)
    context.configure(connection=connection, target_metadata=DBBase.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    engine = create_async_engine(database_url_from_env())
    try:
        async with engine.begin() as connection:
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()

connection = context.config.attributes.get('connection')
if context.is_offline_mode():
    raise RuntimeError('Миграции требуют подключения к PostgreSQL.')
if connection is not None:
    run_migrations(connection)
else:
    asyncio.run(run_online())
