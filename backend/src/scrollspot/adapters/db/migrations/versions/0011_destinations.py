"""Ordered additional destinations on a trip."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "trips",
        sa.Column(
            "additional_destinations", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=True
        ),
    )


def downgrade() -> None:
    # Freeze the 0010-compatible artwork and manual marker here, not in app code.
    op.execute(
        "UPDATE trips SET cover = 'skyline' "
        "WHERE cover = 'liberty' AND cover_chosen_for = 'by hand'"
    )
    op.execute("UPDATE trips SET cover = NULL, cover_chosen_for = NULL WHERE cover = 'liberty'")
    op.drop_column("trips", "additional_destinations")
