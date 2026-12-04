"""L2-M08 quality, review and final-publication durable state.

Revision ID: l2m08_0001
Revises: l2m07_0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "l2m08_0001"
down_revision: str | Sequence[str] | None = "l2m07_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from data_platform.layer2_processing.m08_quality_review.infrastructure.db.models import Base

    bind = op.get_bind()
    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError("L2-M08 review/publication history is preserved by roll-forward migrations")
