from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, text


def upgrade_database(connection: Connection) -> None:
    config = Config(str(Path(__file__).resolve().parents[2] / 'alembic.ini'))
    config.attributes['connection'] = connection
    command.upgrade(config, 'head')


def lock_migrations(connection: Connection) -> None:
    connection.execute(text('SELECT pg_advisory_xact_lock(779005421)'))
