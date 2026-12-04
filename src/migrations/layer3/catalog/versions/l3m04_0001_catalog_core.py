"""Create the L3-M04 metadata, evidence and lineage catalog.

Revision ID: l3m04_0001
Revises:
Create Date: 2026-11-21
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import text

from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import Base

revision: str = "l3m04_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("layer3_catalog",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("CREATE SCHEMA IF NOT EXISTS layer3_catalog"))
    Base.metadata.create_all(bind=bind, checkfirst=True)
    bind.execute(text("REVOKE CREATE ON SCHEMA layer3_catalog FROM PUBLIC"))


def downgrade() -> None:
    raise RuntimeError("L3-M04 history is forward-corrective; destructive downgrade is forbidden")
