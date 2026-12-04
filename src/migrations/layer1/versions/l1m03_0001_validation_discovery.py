"""Create the L1-M03 validation/discovery schema objects.

Revision ID: l1m03_0001
Revises: l1m01_0001
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.models import Base

revision: str = "l1m03_0001"
down_revision: str | None = "l1m01_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    # This metadata contains only M03-owned m03_* objects.
    Base.metadata.drop_all(bind=op.get_bind(), checkfirst=True)
