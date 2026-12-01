"""Create the independent L3-M02 core: schema, roles and artifact/page/manifest/current anchors.

Revision ID: l3m02_0001
Revises: None
"""

from alembic import op
from sqlalchemy import text

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    CORE_TABLES,
    metadata,
)

revision = "l3m02_0001"
down_revision = None
branch_labels = None
depends_on = None

_ROLES = ("l3_m02_migrator", "l3_m02_writer", "l3_m02_reader")
_WRITER_MUTABLE = ("m02_artifact_versions", "m02_memberships", "m02_current_scope_projections")
_WRITER_APPEND = (
    "m02_artifact_items",
    "m02_page_receipts",
    "m02_manifest_bindings",
    "m02_manifest_artifacts",
    "m02_visibility_commands",
    "m02_audit_events",
)
_READER_SELECT = ("m02_manifest_bindings", "m02_memberships", "m02_current_scope_projections")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(text("CREATE SCHEMA IF NOT EXISTS layer3_vector"))
    metadata.create_all(bind=bind, tables=list(CORE_TABLES), checkfirst=True)
    if bind.dialect.name != "postgresql":
        return
    creates = "\n".join(
        f"IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN "  # noqa: S608
        f"CREATE ROLE {role} NOLOGIN; END IF;"
        for role in _ROLES  # constant role names, never input
    )
    bind.execute(text(f"DO $$ BEGIN\n{creates}\nEND $$"))
    bind.execute(text("REVOKE ALL ON SCHEMA layer3_vector FROM PUBLIC"))
    bind.execute(text("GRANT USAGE, CREATE ON SCHEMA layer3_vector TO l3_m02_migrator"))
    bind.execute(text("GRANT USAGE ON SCHEMA layer3_vector TO l3_m02_writer, l3_m02_reader"))
    for table in _WRITER_MUTABLE:
        bind.execute(
            text(f"GRANT SELECT, INSERT, UPDATE ON layer3_vector.{table} TO l3_m02_writer")
        )
    for table in _WRITER_APPEND:
        bind.execute(text(f"GRANT SELECT, INSERT ON layer3_vector.{table} TO l3_m02_writer"))
    for table in _READER_SELECT:
        bind.execute(text(f"GRANT SELECT ON layer3_vector.{table} TO l3_m02_reader"))
    bind.execute(text("GRANT INSERT ON layer3_vector.m02_audit_events TO l3_m02_reader"))
    bind.execute(
        text("GRANT USAGE ON ALL SEQUENCES IN SCHEMA layer3_vector TO l3_m02_writer, l3_m02_reader")
    )


def downgrade() -> None:
    raise RuntimeError("L3-M02 history uses forward correction; destructive downgrade is forbidden")
