"""Create the independent L3-M01 curated core.

Revision ID: l3m01_0001
Revises: None
"""

from alembic import op
from sqlalchemy import text

from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import Base

revision = "l3m01_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(text("CREATE SCHEMA IF NOT EXISTS layer3_curated"))
    Base.metadata.create_all(bind=bind, checkfirst=True)
    if bind.dialect.name == "postgresql":
        bind.execute(
            text("""
            DO $$ BEGIN
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='l3_m01_writer') THEN
                CREATE ROLE l3_m01_writer NOLOGIN;
              END IF;
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='l3_m01_reader') THEN
                CREATE ROLE l3_m01_reader NOLOGIN;
              END IF;
              IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='l3_m01_migrator') THEN
                CREATE ROLE l3_m01_migrator NOLOGIN;
              END IF;
            END $$
        """)
        )
        bind.execute(
            text("""
            CREATE OR REPLACE VIEW layer3_curated.m01_current_memberships AS
            SELECT m.organization_id, m.object_kind, m.object_identity, m.object_version,
                   m.artifact_id, m.artifact_version, m.manifest_id, m.manifest_version
              FROM layer3_curated.m01_memberships m
              JOIN layer3_curated.m01_current_scope_projections p
                ON p.organization_id=m.organization_id AND p.manifest_id=m.manifest_id
               AND p.manifest_version=m.manifest_version
             WHERE m.state='CURRENT'
        """)
        )
        bind.execute(text("GRANT USAGE ON SCHEMA layer3_curated TO l3_m01_writer, l3_m01_reader"))
        bind.execute(
            text(
                "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA "
                "layer3_curated TO l3_m01_writer"
            )
        )
        bind.execute(
            text("GRANT SELECT ON layer3_curated.m01_current_memberships TO l3_m01_reader")
        )


def downgrade() -> None:
    raise RuntimeError("L3-M01 history uses forward correction; destructive downgrade is forbidden")
