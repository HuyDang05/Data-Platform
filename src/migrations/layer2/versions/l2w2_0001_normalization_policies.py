"""Wave 2 policy, schema, drift and normalization evidence persistence.

Revision ID: l2w2_0001
Revises: l2w1_0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "l2w2_0001"
down_revision: str | Sequence[str] | None = "l2w1_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
        CANONICAL_SCHEMAS,
        DUPLICATE_MEMBERS,
        POLICY_ASSIGNMENTS,
        POLICY_HISTORY,
        REJECTED_RECORDS,
        SCHEMA_BASELINE_CANDIDATES,
        SCHEMA_BASELINES,
    )

    bind = op.get_bind()
    for table in (
        POLICY_ASSIGNMENTS,
        POLICY_HISTORY,
        CANONICAL_SCHEMAS,
        SCHEMA_BASELINES,
        SCHEMA_BASELINE_CANDIDATES,
        DUPLICATE_MEMBERS,
        REJECTED_RECORDS,
    ):
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError("Wave 2 policy and normalization evidence is preserved by roll-forward")
