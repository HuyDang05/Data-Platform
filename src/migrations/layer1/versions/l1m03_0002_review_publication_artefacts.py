"""Add durable review and immutable artefact state.

Revision ID: l1m03_0002
Revises: l1m03_0001
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from sqlalchemy import inspect, text

revision: str = "l1m03_0002"
down_revision: str | None = "l1m03_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names(schema="layer1_integration"))
    if "m03_immutable_artefacts" not in tables or "m03_candidate_reviews" not in tables:
        from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.models import (
            Base,
        )

        Base.metadata.create_all(bind=bind, checkfirst=True)
    columns = {
        item["name"]
        for item in inspect(bind).get_columns(
            "m03_manifest_candidates", schema="layer1_integration"
        )
    }
    if "decision_version" not in columns:
        op.execute(
            text(
                "ALTER TABLE layer1_integration.m03_manifest_candidates "
                "ADD COLUMN decision_version INTEGER NOT NULL DEFAULT 0"
            )
        )


def downgrade() -> None:
    op.drop_table("m03_candidate_reviews", schema="layer1_integration", if_exists=True)
    op.drop_table("m03_immutable_artefacts", schema="layer1_integration", if_exists=True)
    op.execute(
        text(
            "ALTER TABLE layer1_integration.m03_manifest_candidates "
            "DROP COLUMN IF EXISTS decision_version"
        )
    )
