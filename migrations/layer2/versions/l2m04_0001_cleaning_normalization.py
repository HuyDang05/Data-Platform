"""Create L2-M04 durable cleaning and normalization state.

Revision ID: l2m04_0001
Revises: l2m03_0001
"""

from collections.abc import Sequence

from alembic import op

from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
    LAYER2_SCHEMA,
    Base,
)

revision: str = "l2m04_0001"
down_revision: str | Sequence[str] | None = "l2m03_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER2_SCHEMA}")
    bind = op.get_bind()
    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError(
        "L2-M04 uses forward corrective migrations; normalization history is preserved"
    )
