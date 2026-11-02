"""Wave 1 complete-only roots and dependency failure metadata.

Revision ID: l2w1_0001
Revises: l2r_0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "l2w1_0001"
down_revision: str | Sequence[str] | None = "l2r_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer2_processing"


def upgrade() -> None:
    from data_platform.layer2.database_api_mcp_ingestion.infrastructure.db.models import (
        CollectionPageRow,
        CollectionRootRow,
    )

    bind = op.get_bind()
    CollectionRootRow.__table__.create(bind=bind, checkfirst=True)
    CollectionPageRow.__table__.create(bind=bind, checkfirst=True)
    inspector = sa.inspect(bind)
    columns = {
        str(column["name"]) for column in inspector.get_columns("m01_step_runs", schema=SCHEMA)
    }
    if "terminal_reason_code" not in columns:
        op.add_column(
            "m01_step_runs",
            sa.Column("terminal_reason_code", sa.String(length=64), nullable=True),
            schema=SCHEMA,
        )
    if "blocked_by_step_run_id" not in columns:
        op.add_column(
            "m01_step_runs",
            sa.Column("blocked_by_step_run_id", sa.Uuid(), nullable=True),
            schema=SCHEMA,
        )
    indexes = {
        str(index["name"]) for index in inspector.get_indexes("m03_unit_receipts", schema=SCHEMA)
    }
    if "ix_m03_units_session_sequence" not in indexes:
        op.create_index(
            "ix_m03_units_session_sequence",
            "m03_unit_receipts",
            ["organization_id", "session_id", "sequence"],
            schema=SCHEMA,
        )


def downgrade() -> None:
    raise RuntimeError("Wave 1 correctness evidence is preserved by forward migrations")
