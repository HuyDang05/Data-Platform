"""L2-M07 chunking and embedding durable state.

Revision ID: l2m07_0001
Revises: l2m06_0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "l2m07_0001"
down_revision: str | Sequence[str] | None = "l2m06_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.models import Base

    bind = op.get_bind()
    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError("L2-M07 chunk/vector lineage is preserved by roll-forward migrations")
