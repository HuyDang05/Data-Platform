"""Expression indexes for the curated read pushdown filters.

The curated reader filters ``m01_curated_objects`` by ``organization_id``, ``object_kind`` and
exact-equality keys extracted from the JSONB ``body`` (see ``projections._pushdown``). Without an
index every selective read detoasts every body of the kind: a ``LIST_RECORDS`` narrowed to one
``source_record_reference`` read the whole 509 MB table and took ~29 s on the Mongo scope.

Each index leads with ``(organization_id, object_kind)`` and indexes the exact expression the
reader emits (``body ->> '<key>'``), so the planner can use it for any object kind. Indexes are
built ``CONCURRENTLY`` (no write lock on a live store) and idempotently; the migration is
PostgreSQL-only and a no-op on the SQLite test twin.

Operations: building six expression indexes over a large table can take minutes, longer than the
60 s budget of the in-process migration runner. Apply it once with the Alembic CLI
(``alembic -c alembic-layer3-curated.ini upgrade head``) before restarting the services; the
runner then finds the head already applied. Deploy the code that expects ``l3m01_0002`` together
with (after) this migration — the supported-head check is exact.

Revision ID: l3m01_0002
Revises: l3m01_0001
"""

from alembic import op
from sqlalchemy import text

revision = "l3m01_0002"
down_revision = "l3m01_0001"
branch_labels = None
depends_on = None

#: (index name, indexed body keys) — keep in step with ``projections._pushdown``.
BODY_LOOKUP_INDEXES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ix_m01_obj_record_lookup", ("collection", "source_record_reference")),
    ("ix_m01_obj_entity_id", ("entity_id",)),
    ("ix_m01_obj_fact_key", ("fact_key",)),
    ("ix_m01_obj_document_id", ("document_id",)),
    ("ix_m01_obj_relation_subject", ("subject_id",)),
    ("ix_m01_obj_relation_object", ("object_id",)),
)


#: Static DROP statements for leftover INVALID builds (identifiers are module constants).
DROP_INVALID = {
    name: f"DROP INDEX CONCURRENTLY IF EXISTS layer3_curated.{name}"
    for name, _ in BODY_LOOKUP_INDEXES
}


def index_statement(name: str, keys: tuple[str, ...]) -> str:
    expressions = ", ".join(f"(body ->> '{key}')" for key in keys)
    return (
        f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} "
        f"ON layer3_curated.m01_curated_objects (organization_id, object_kind, {expressions})"
    )


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    # CONCURRENTLY cannot run inside a transaction block.
    with op.get_context().autocommit_block():
        bind = op.get_bind()
        # Index builds over a large table outlive the launcher's 60 s statement budget; they are
        # online (CONCURRENTLY), so lift the statement/transaction limits for this session only
        # and keep a bounded lock wait so a long-running writer cannot stall the build forever.
        bind.execute(text("SET statement_timeout = 0"))
        bind.execute(text("SET transaction_timeout = 0"))
        bind.execute(text("SET lock_timeout = '30s'"))
        names = [name for name, _ in BODY_LOOKUP_INDEXES]
        # A previously interrupted concurrent build leaves an INVALID index that IF NOT EXISTS
        # would keep forever; drop such leftovers (only our own constant names) and rebuild.
        invalid = set(
            bind.execute(
                text(
                    "SELECT c.relname FROM pg_index i "
                    "JOIN pg_class c ON c.oid = i.indexrelid "
                    "JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'layer3_curated' AND NOT i.indisvalid "
                    "AND c.relname = ANY(:names)"
                ),
                {"names": names},
            ).scalars()
        )
        for name, keys in BODY_LOOKUP_INDEXES:
            if name in invalid:
                bind.execute(text(DROP_INVALID[name]))
            bind.execute(text(index_statement(name, keys)))
        bind.execute(text("ANALYZE layer3_curated.m01_curated_objects"))


def downgrade() -> None:
    raise RuntimeError("L3-M01 history uses forward correction; destructive downgrade is forbidden")
