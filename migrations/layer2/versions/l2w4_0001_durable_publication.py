"""Wave 4 durable encrypted artifact publication metadata.

Revision ID: l2w4_0001
Revises: l2w3_0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "l2w4_0001"
down_revision: str | Sequence[str] | None = "l2w3_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from data_platform.layer2_processing.artifact_store.infrastructure.db.models import Base

    bind = op.get_bind()
    for table in Base.metadata.sorted_tables:
        table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError("Wave 4 publication history is preserved by roll-forward migrations")
