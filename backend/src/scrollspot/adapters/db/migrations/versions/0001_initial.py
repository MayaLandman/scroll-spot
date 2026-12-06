"""Initial schema, carrying over data from the pre-SQLAlchemy reel2map database.

Revision ID: 0001
Revises:
Create Date: 2026-12-06
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

JsonType = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "extraction_jobs",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner", sa.String(64), nullable=False, server_default="local"),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(64)),
        sa.Column("error", sa.Text),
        sa.Column("options", JsonType, nullable=False),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column("place_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cached", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("result", JsonType),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_extraction_jobs_status", "extraction_jobs", ["status"])
    op.create_index("ix_jobs_owner_created", "extraction_jobs", ["owner", "created_at"])

    op.create_table(
        "saved_places",
        sa.Column("owner", sa.String(64), primary_key=True, server_default="local"),
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("saved_at", sa.Float, nullable=False),
        sa.Column("data", JsonType, nullable=False),
    )
    op.create_index("ix_places_owner_saved", "saved_places", ["owner", "saved_at"])

    op.create_table(
        "result_cache",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("created_at", sa.Float, nullable=False),
        sa.Column("result", JsonType, nullable=False),
    )
    op.create_index("ix_result_cache_created_at", "result_cache", ["created_at"])

    _import_legacy()


def _import_legacy() -> None:
    """reel2map 0.1 kept `jobs`, `places` and `results` tables with JSON text columns.
    Copy saved places and job history over, then drop the old tables (the cache is
    rebuilt on demand)."""
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    if "places" in existing:
        for row in bind.execute(sa.text("SELECT id, saved_at, data FROM places")).mappings():
            bind.execute(
                sa.text(
                    "INSERT INTO saved_places (owner, id, saved_at, data) "
                    "VALUES ('local', :id, :saved_at, :data)"
                ),
                {"id": row["id"], "saved_at": row["saved_at"], "data": row["data"]},
            )
    if "jobs" in existing:
        now = datetime.now(UTC)
        query = "SELECT id, url, status, stage, error, created_at, result FROM jobs"
        for row in bind.execute(sa.text(query)).mappings():
            result = json.loads(row["result"]) if row["result"] else None
            status = row["status"] if row["status"] in ("done", "failed") else "failed"
            bind.execute(
                sa.text(
                    "INSERT INTO extraction_jobs (id, owner, url, status, stage, error, options, "
                    "summary, place_count, cached, result, created_at, updated_at) VALUES "
                    "(:id, 'local', :url, :status, NULL, :error, :options, :summary, :count, "
                    ":cached, :result, :created, :updated)"
                ).bindparams(
                    sa.bindparam("created", type_=sa.DateTime(timezone=True)),
                    sa.bindparam("updated", type_=sa.DateTime(timezone=True)),
                ),
                {
                    "id": row["id"],
                    "url": row["url"],
                    "status": status,
                    "error": row["error"],
                    "options": "{}",
                    "summary": (result or {}).get("summary", ""),
                    "count": len((result or {}).get("places", [])),
                    "cached": bool((result or {}).get("cached")),
                    "result": row["result"],
                    "created": datetime.fromisoformat(row["created_at"]),
                    "updated": now,
                },
            )
    for table in ("jobs", "places", "results"):
        if table in existing:
            op.drop_table(table)


def downgrade() -> None:
    op.drop_table("result_cache")
    op.drop_table("saved_places")
    op.drop_table("extraction_jobs")
