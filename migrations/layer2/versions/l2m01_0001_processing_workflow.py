"""Create L2-M01 durable workflow state.

Revision ID: l2m01_0001
Revises: None
"""

from collections.abc import Sequence

from alembic import op

from data_platform.layer2_processing.m01_processing_workflow.infrastructure.db.models import (
    LAYER2_SCHEMA,
    Base,
)

revision: str = "l2m01_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("layer2_processing",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER2_SCHEMA}")
    bind = op.get_bind()
    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError(
        "L2-M01 uses forward corrective migrations; durable workflow history is preserved"
    )
