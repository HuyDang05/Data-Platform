"""Entity lookup keys: resolve a name, code, e-mail or phone to a canonical entity.

Two small side tables (see ``domain.lookup_keys``):

* ``m01_record_lookup_keys`` — identifying keys of each curated record, by M04 output checksum.
* ``m01_member_output_refs`` — the M04 output checksum and entity type behind each entity member.

``LOOKUP_ENTITY`` joins them and returns only entities visible in the requested manifest. New
pages fill both tables as they are written; rows that existed before this revision are filled
once by ``scripts/backfill_l3m01_lookup_keys.py`` (records from this store, member checksums read
back from the sealed L2-M05 batches). Until then a lookup honestly finds nothing.

Revision ID: l3m01_0003
Revises: l3m01_0002
"""

from alembic import op
from sqlalchemy import text

from data_platform.layer3.curated_store.infrastructure.db.models import (
    MEMBER_OUTPUT_REFS,
    RECORD_LOOKUP_KEYS,
    Base,
)

revision = "l3m01_0003"
down_revision = "l3m01_0002"
branch_labels = None
depends_on = None

#: NAME prefix search needs a pattern-ops index (the default collation cannot serve LIKE 'x%').
PREFIX_INDEX = (
    "CREATE INDEX IF NOT EXISTS ix_m01_lookup_key_prefix "
    "ON layer3_curated.m01_record_lookup_keys "
    "(organization_id, key_kind, key_value varchar_pattern_ops)"
)


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(
        bind=bind, tables=[RECORD_LOOKUP_KEYS, MEMBER_OUTPUT_REFS], checkfirst=True
    )
    if bind.dialect.name != "postgresql":
        return
    bind.execute(text(PREFIX_INDEX))
    bind.execute(
        text(
            "GRANT SELECT, INSERT ON layer3_curated.m01_record_lookup_keys, "
            "layer3_curated.m01_member_output_refs TO l3_m01_writer"
        )
    )


def downgrade() -> None:
    raise RuntimeError("L3-M01 history uses forward correction; destructive downgrade is forbidden")
