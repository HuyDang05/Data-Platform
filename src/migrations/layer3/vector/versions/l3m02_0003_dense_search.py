"""Add ``vector(1024)`` dense rows (cosine exact oracle) and a capability-gated HNSW index.

Revision ID: l3m02_0003
Revises: l3m02_0002

The pgvector extension must be available on the target; if it is not, this revision fails loudly
and M02 stays BLOCKED (no silent fallback to a non-vector type on PostgreSQL). HNSW (m=16,
ef_construction=64, pgvector defaults) is derived acceleration only; exact search disables index
scans and the runtime uses it only after the CP04 parity gate.
"""

from alembic import op
from sqlalchemy import text

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    DENSE_VECTORS,
    metadata,
)

revision = "l3m02_0003"
down_revision = "l3m02_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    metadata.create_all(bind=bind, tables=[DENSE_VECTORS], checkfirst=True)
    if bind.dialect.name != "postgresql":
        return
    bind.execute(
        text(
            """
            DO $$
            DECLARE version text;
            BEGIN
              SELECT extversion INTO version FROM pg_extension WHERE extname = 'vector';
              IF version IS NOT NULL
                 AND string_to_array(split_part(version, '-', 1), '.')::int[] >= ARRAY[0,5,0] THEN
                CREATE INDEX IF NOT EXISTS ix_m02_dense_hnsw_cosine
                  ON layer3_vector.m02_dense_vectors
                  USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
              END IF;
            END $$
            """
        )
    )
    bind.execute(text("GRANT SELECT, INSERT ON layer3_vector.m02_dense_vectors TO l3_m02_writer"))
    bind.execute(text("GRANT SELECT ON layer3_vector.m02_dense_vectors TO l3_m02_reader"))
    bind.execute(
        text("GRANT USAGE ON ALL SEQUENCES IN SCHEMA layer3_vector TO l3_m02_writer, l3_m02_reader")
    )


def downgrade() -> None:
    raise RuntimeError("L3-M02 history uses forward correction; destructive downgrade is forbidden")
