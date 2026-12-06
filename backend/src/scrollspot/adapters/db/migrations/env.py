"""Alembic environment. Runs against the connection handed over by `migrate()`, or
against SCROLLSPOT_DATABASE_URL when invoked from the `alembic` command line."""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine

from scrollspot.adapters.db.tables import Base
from scrollspot.core.config import get_settings

config = context.config
target_metadata = Base.metadata


def run() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(
            connection=connection, target_metadata=target_metadata, render_as_batch=True
        )
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(get_settings().resolved_database_url)
    with engine.begin() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


run()
