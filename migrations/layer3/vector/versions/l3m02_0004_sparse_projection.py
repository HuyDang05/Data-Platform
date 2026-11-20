"""Optional, capability-gated ``sparsevec`` projection of lexical term rows.

Revision ID: l3m02_0004
Revises: l3m02_0003

Only when pgvector >= 0.7.0 is installed. The projection is derived (M07 zero-based term id ->
pgvector one-based index) for rows with nnz <= 1000; ``m02_lexical_term_weights`` stays the
audit/fallback authority and exact scoring never depends on this column.
"""

from alembic import op
from sqlalchemy import text

revision = "l3m02_0004"
down_revision = "l3m02_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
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
                 AND string_to_array(split_part(version, '-', 1), '.')::int[] >= ARRAY[0,7,0] THEN
                ALTER TABLE layer3_vector.m02_lexical_vectors
                  ADD COLUMN IF NOT EXISTS sparse_projection sparsevec;
                CREATE OR REPLACE FUNCTION layer3_vector.m02_refresh_sparse_projection()
                RETURNS integer LANGUAGE sql AS $fn$
                  WITH projected AS (
                    SELECT v.row_id,
                           ('{' || string_agg((w.term_id + 1) || ':' || w.weight, ','
                                              ORDER BY w.term_id)
                            || '}/' || p.dimension)::sparsevec AS value
                      FROM layer3_vector.m02_lexical_vectors v
                      JOIN layer3_vector.m02_embedding_profiles p
                        ON p.organization_id = v.organization_id
                       AND p.profile_root = v.profile_root
                      JOIN layer3_vector.m02_lexical_term_weights w
                        ON w.organization_id = v.organization_id
                       AND w.profile_root = v.profile_root
                       AND w.chunk_id = v.chunk_id
                       AND w.chunk_version = v.chunk_version
                     WHERE v.sparse_projection IS NULL AND v.nonzero_count <= 1000
                     GROUP BY v.row_id, p.dimension
                  ), updated AS (
                    UPDATE layer3_vector.m02_lexical_vectors v
                       SET sparse_projection = projected.value
                      FROM projected WHERE projected.row_id = v.row_id
                    RETURNING 1
                  )
                  SELECT count(*)::integer FROM updated
                $fn$;
              END IF;
            END $$
            """
        )
    )


def downgrade() -> None:
    raise RuntimeError("L3-M02 history uses forward correction; destructive downgrade is forbidden")
