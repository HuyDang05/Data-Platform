"""Add lossless M01 runtime payloads required for durable rehydration.

Revision ID: l2r_0001
Revises: l2m05_0001
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.engine.reflection import Inspector

revision: str = "l2r_0001"
down_revision: str | Sequence[str] | None = "l2m05_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer2_processing"
TABLES = (
    "m01_inbox_records",
    "m01_processing_runs",
    "m01_workflow_snapshots",
    "m01_step_runs",
    "m01_checkpoint_references",
    "m01_control_commands",
    "m01_command_deliveries",
)

M04_PAYLOAD_TABLES = (
    "m04_command_inbox",
    "m04_sessions",
    "m04_policy_versions",
    "m04_input_receipts",
    "m04_unit_receipts",
    "m04_field_index",
    "m04_transformation_events",
    "m04_lineage_edges",
    "m04_validation_observations",
    "m04_duplicate_groups",
    "m04_checkpoints",
    "m04_outputs",
    "m04_batch_receipts",
    "m04_content_staging",
)

M05_PAYLOAD_TABLES = (
    "m05_command_inbox",
    "m05_sessions",
    "m05_work_manifests",
    "m05_members",
    "m05_candidates",
    "m05_features",
    "m05_conflicts",
    "m05_decisions",
    "m05_entity_heads",
    "m05_snapshots",
    "m05_memberships",
    "m05_relations",
    "m05_transitions",
    "m05_evaluations",
    "m05_checkpoints",
    "m05_batches",
)


def _columns(inspector: Inspector, table: str) -> set[str]:
    return {str(column["name"]) for column in inspector.get_columns(table, schema=SCHEMA)}


def _add_column_if_missing(table: str, column: sa.Column[Any]) -> None:
    if column.name not in _columns(sa.inspect(op.get_bind()), table):
        op.add_column(table, column, schema=SCHEMA)


def upgrade() -> None:
    for table in TABLES:
        _add_column_if_missing(
            table,
            sa.Column("domain_payload", sa.LargeBinary(), nullable=True),
        )
    for table in M04_PAYLOAD_TABLES:
        _add_column_if_missing(
            table,
            sa.Column("safe_payload", sa.LargeBinary(), nullable=True),
        )
    _add_column_if_missing(
        "m04_sessions",
        sa.Column("semantic_effect_key", sa.String(length=64), nullable=True),
    )
    indexes = {
        str(index["name"])
        for index in sa.inspect(op.get_bind()).get_indexes("m04_sessions", schema=SCHEMA)
    }
    if "ix_m04_sessions_semantic_effect_key" not in indexes:
        op.create_index(
            "ix_m04_sessions_semantic_effect_key",
            "m04_sessions",
            ["semantic_effect_key"],
            schema=SCHEMA,
        )
    from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
        BATCH_PAGES,
    )

    BATCH_PAGES.create(bind=op.get_bind(), checkfirst=True)
    for table in M05_PAYLOAD_TABLES:
        _add_column_if_missing(
            table,
            sa.Column("safe_payload", sa.LargeBinary(), nullable=True),
        )
    from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db import (
        models as m05_models,
    )

    effects: Any = vars(m05_models)["EFFECTS"]
    batch_pages: Any = vars(m05_models)["BATCH_PAGES"]
    effects.create(bind=op.get_bind(), checkfirst=True)
    batch_pages.create(bind=op.get_bind(), checkfirst=True)
    for column, column_type in (
        ("producer_module", sa.String(length=16)),
        ("command_id", sa.Uuid()),
        ("checksum_sha256", sa.String(length=64)),
    ):
        op.alter_column(
            "m01_effect_receipt_links",
            column,
            existing_type=column_type,
            nullable=True,
            schema=SCHEMA,
        )


def downgrade() -> None:
    raise RuntimeError("Layer 2 workflow history is preserved by forward corrective migrations")
