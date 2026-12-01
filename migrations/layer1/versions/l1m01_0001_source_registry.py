"""Create the L1-M01 source registry schema.

Revision ID: l1m01_0001
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    LAYER1_SCHEMA,
    Base,
)

revision: str = "l1m01_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("l1_m01",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {LAYER1_SCHEMA}")
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), checkfirst=True)
    op.execute(f"DROP SCHEMA IF EXISTS {LAYER1_SCHEMA}")
