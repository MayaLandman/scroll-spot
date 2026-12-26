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
    # The 0010 application cannot deserialize the new Liberty artwork.
    op.execute("UPDATE trips SET cover = 'skyline' WHERE cover = 'liberty'")
    op.drop_column("trips", "additional_destinations")
