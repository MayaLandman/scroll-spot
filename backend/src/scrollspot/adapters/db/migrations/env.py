"""Alembic environment. Runs against the connection handed over by `migrate()`, or
against SCROLLSPOT_DATABASE_URL when invoked from the `alembic` command line."""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine

from scrollspot.adapters.db.tables import Base
from scrollspot.core.config import get_settings

config = context.config
target_metadata = Base.metadata

TIMEOUTS = ("SET LOCAL lock_timeout = '5s'", "SET LOCAL statement_timeout = '5min'")
"""On Postgres a migration waits at most 5 seconds for a lock and runs at most 5 minutes:
a change that would queue every request behind it fails instead, and is retried."""


def _with_timeouts() -> None:
    for statement in TIMEOUTS:
        context.execute(statement)


def run() -> None:
    if context.is_offline_mode():
        # `alembic upgrade <from>:<to> --sql`: the SQL a migration runs on Postgres, written
        # out instead of run, for Squawk to check (`make lint`, CI).
        context.configure(
            url="postgresql+psycopg://",
            target_metadata=target_metadata,
            literal_binds=True,
        )
        with context.begin_transaction():
            _with_timeouts()
            context.run_migrations()
        return
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(
            connection=connection, target_metadata=target_metadata, render_as_batch=True
        )
        with context.begin_transaction():
            if connection.dialect.name == "postgresql":
                _with_timeouts()
            context.run_migrations()
        return
    engine = create_engine(get_settings().resolved_database_url)
    with engine.begin() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            if conn.dialect.name == "postgresql":
                _with_timeouts()
            context.run_migrations()


run()
