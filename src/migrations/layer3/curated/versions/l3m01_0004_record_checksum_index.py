"""Expression index for ``LIST_ENTITY_RECORDS`` (records by their M04 output checksum).

``LIST_ENTITY_RECORDS`` selects the curated records whose ``body ->> 'item_checksum'`` is one of
an entity's member output checksums. Without an index the read detoasts every record body of the
manifest (26 s for one customer on the Mongo scope, beyond the 30 s M01 budget with the other
reads). The index leads with ``(organization_id, object_kind)`` like the ``l3m01_0002`` indexes.

Built ``CONCURRENTLY`` (no write lock on a live store) and idempotently, after dropping a leftover
INVALID build of the same name; PostgreSQL only, a no-op on the SQLite test twin. Apply it with
the Alembic CLI (``alembic -c alembic-layer3-curated.ini upgrade head``) before restarting.

Revision ID: l3m01_0004
Revises: l3m01_0003
"""

from alembic import op
from sqlalchemy import text

revision = "l3m01_0004"
down_revision = "l3m01_0003"
branch_labels = None
depends_on = None

INDEX_NAME = "ix_m01_obj_item_checksum"
INDEX_STATEMENT = (
    f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {INDEX_NAME} "
    "ON layer3_curated.m01_curated_objects "
    "(organization_id, object_kind, (body ->> 'item_checksum'))"
)
DROP_INVALID = f"DROP INDEX CONCURRENTLY IF EXISTS layer3_curated.{INDEX_NAME}"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    with op.get_context().autocommit_block():
        bind = op.get_bind()
        bind.execute(text("SET statement_timeout = 0"))
        bind.execute(text("SET transaction_timeout = 0"))
        bind.execute(text("SET lock_timeout = '30s'"))
        invalid = bind.execute(
            text(
                "SELECT 1 FROM pg_index i "
                "JOIN pg_class c ON c.oid = i.indexrelid "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'layer3_curated' AND NOT i.indisvalid "
                "AND c.relname = :name"
            ),
            {"name": INDEX_NAME},
        ).first()
        if invalid is not None:
            bind.execute(text(DROP_INVALID))
        bind.execute(text(INDEX_STATEMENT))
        bind.execute(text("ANALYZE layer3_curated.m01_curated_objects"))


def downgrade() -> None:
    raise RuntimeError("L3-M01 history uses forward correction; destructive downgrade is forbidden")
