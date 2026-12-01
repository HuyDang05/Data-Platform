"""L3-M04 coordination: job phases, routed store work, job references, reference receipts.

Revision ID: l3m04_0002
Revises: l3m04_0001
Create Date: 2026-11-21

Idempotent and forward-only: ``l3m04_0001`` creates tables from the current metadata, so on a
fresh database these columns/tables already exist and every statement below is a no-op.
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import text

from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    JOB_REFERENCES,
    REFERENCE_RECEIPTS,
)

revision: str = "l3m04_0002"
down_revision: str | None = "l3m04_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_S = "layer3_catalog"
_STATEMENTS = (
    f"ALTER TABLE {_S}.m04_jobs ADD COLUMN IF NOT EXISTS phase VARCHAR(16)",
    f"ALTER TABLE {_S}.m04_jobs "
    "ADD COLUMN IF NOT EXISTS planned_entry_count INTEGER NOT NULL DEFAULT 0",
    f"ALTER TABLE {_S}.m04_jobs ADD COLUMN IF NOT EXISTS planned_at TIMESTAMPTZ",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS group_kind VARCHAR(64)",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS producer_module VARCHAR(16)",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS attempt INTEGER NOT NULL DEFAULT 0",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS item_count INTEGER",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS item_root VARCHAR(64)",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS safe_error_code VARCHAR(128)",
    f"ALTER TABLE {_S}.m04_routes ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ",
    f"ALTER TABLE {_S}.m04_manifest_entries ADD COLUMN IF NOT EXISTS producer_module VARCHAR(16)",
    f"ALTER TABLE {_S}.m04_manifest_entries ADD COLUMN IF NOT EXISTS source_reference_ids JSONB",
    f"ALTER TABLE {_S}.m04_manifest_entries ADD COLUMN IF NOT EXISTS evidence_reference_ids JSONB",
    f"CREATE INDEX IF NOT EXISTS ix_m04_route_job_state ON {_S}.m04_routes (job_id, state)",
    f"CREATE INDEX IF NOT EXISTS ix_m04_route_state_updated ON {_S}.m04_routes (state, updated_at)",
)


def upgrade() -> None:
    bind = op.get_bind()
    for statement in _STATEMENTS:
        bind.execute(text(statement))
    for table in (JOB_REFERENCES, REFERENCE_RECEIPTS):
        table.create(bind=bind, checkfirst=True)
    bind.execute(text(f"REVOKE CREATE ON SCHEMA {_S} FROM PUBLIC"))


def downgrade() -> None:
    raise RuntimeError("L3-M04 history is forward-corrective; destructive downgrade is forbidden")
