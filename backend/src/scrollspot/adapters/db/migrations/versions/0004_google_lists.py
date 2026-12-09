"""Google Maps lists the user links, to mark saved places that are already in them.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-09
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "google_lists",
        sa.Column("owner", sa.String(64), primary_key=True, server_default="local"),
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("synced_at", sa.Float, nullable=False),
        sa.Column("data", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("google_lists")
