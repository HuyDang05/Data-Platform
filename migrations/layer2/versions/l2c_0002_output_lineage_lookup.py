"""Add indexed M04 output-lineage lookup fields.

Revision ID: l2c_0002
Revises: l2c_0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "l2c_0002"
down_revision: str | Sequence[str] | None = "l2c_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer2_processing"
TABLE = "m04_outputs"


def upgrade() -> None:
    bind = op.get_bind()
    columns = {
        str(column["name"])
        for column in sa.inspect(bind).get_columns(TABLE, schema=SCHEMA)
    }
    definitions = (
        ("lineage_key", sa.String(length=64)),
        ("policy_binding_digest", sa.String(length=64)),
        ("output_id", sa.String(length=64)),
        ("output_version", sa.BigInteger()),
    )
    for name, column_type in definitions:
        if name not in columns:
            op.add_column(
                TABLE,
                sa.Column(name, column_type, nullable=True),
                schema=SCHEMA,
            )

    # OutputVersionReceipt has always been stored as UTF-8 JSON. Backfill in
    # place; malformed legacy data aborts the migration instead of being lost.
    op.execute(
        sa.text(
            """
            UPDATE layer2_processing.m04_outputs
            SET lineage_key = convert_from(safe_payload, 'UTF8')::jsonb ->> 'lineage_key',
                policy_binding_digest = convert_from(safe_payload, 'UTF8')::jsonb
                    ->> 'policy_binding_digest',
                output_id = convert_from(safe_payload, 'UTF8')::jsonb ->> 'output_id',
                output_version = (
                    convert_from(safe_payload, 'UTF8')::jsonb ->> 'output_version'
                )::bigint
            WHERE lineage_key IS NULL
            """
        )
    )
    missing = bind.execute(
        sa.text(
            """
            SELECT count(*)
            FROM layer2_processing.m04_outputs
            WHERE lineage_key IS NULL
               OR policy_binding_digest IS NULL
               OR output_id IS NULL
               OR output_version IS NULL
            """
        )
    ).scalar_one()
    if int(missing) != 0:
        raise RuntimeError(
            "M04 output lineage backfill is incomplete; no rows were deleted"
        )

    for name, _column_type in definitions:
        op.alter_column(TABLE, name, nullable=False, schema=SCHEMA)

    indexes = {
        str(index["name"])
        for index in sa.inspect(bind).get_indexes(TABLE, schema=SCHEMA)
    }
    requested = (
        ("ix_m04_outputs_lineage_lookup", ["organization_id", "lineage_key"]),
        (
            "ix_m04_outputs_policy_lookup",
            ["organization_id", "lineage_key", "policy_binding_digest"],
        ),
    )
    for name, fields in requested:
        if name not in indexes:
            op.create_index(name, TABLE, fields, schema=SCHEMA)


def downgrade() -> None:
    raise RuntimeError("M04 output lineage lookup is enforced by roll-forward")
