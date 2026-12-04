"""Add immutable chunks/citations, profiles, vocabulary and lexical term-weight rows.

Revision ID: l3m02_0002
Revises: l3m02_0001
"""

from alembic import op
from sqlalchemy import text

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    CHUNK_VERSIONS,
    EMBEDDING_PROFILES,
    LEXICAL_TERM_WEIGHTS,
    LEXICAL_VECTORS,
    VOCABULARY_TERMS,
    metadata,
)

revision = "l3m02_0002"
down_revision = "l3m02_0001"
branch_labels = None
depends_on = None

_TABLES = (
    CHUNK_VERSIONS,
    EMBEDDING_PROFILES,
    VOCABULARY_TERMS,
    LEXICAL_VECTORS,
    LEXICAL_TERM_WEIGHTS,
)


def upgrade() -> None:
    bind = op.get_bind()
    metadata.create_all(bind=bind, tables=list(_TABLES), checkfirst=True)
    if bind.dialect.name != "postgresql":
        return
    for table in _TABLES:
        # Owner content is immutable: the writer may insert, never update or delete.
        bind.execute(text(f"GRANT SELECT, INSERT ON layer3_vector.{table.name} TO l3_m02_writer"))
        bind.execute(text(f"GRANT SELECT ON layer3_vector.{table.name} TO l3_m02_reader"))
    bind.execute(
        text("GRANT USAGE ON ALL SEQUENCES IN SCHEMA layer3_vector TO l3_m02_writer, l3_m02_reader")
    )


def downgrade() -> None:
    raise RuntimeError("L3-M02 history uses forward correction; destructive downgrade is forbidden")
