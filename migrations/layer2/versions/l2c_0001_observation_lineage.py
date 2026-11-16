"""Require queryable lineage on normalization observations and purge legacy orphans.

Revision ID: l2c_0001
Revises: l2m08_0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "l2c_0001"
down_revision: str | Sequence[str] | None = "l2m08_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer2_processing"
TABLE = "m04_validation_observations"


def upgrade() -> None:
    bind = op.get_bind()
    columns = {
        str(column["name"])
        for column in sa.inspect(bind).get_columns(TABLE, schema=SCHEMA)
    }
    for name, length in (
        ("run_id", 36),
        ("source_id", 128),
        ("asset_id", 128),
        ("severity", 16),
    ):
        if name not in columns:
            op.add_column(
                TABLE,
                sa.Column(name, sa.String(length=length), nullable=True),
                schema=SCHEMA,
            )

    # Historical rows predate process lineage, so they cannot be assigned safely.
    # Keeping them would mix deleted runs into the next execution and make cleanup impossible.
    op.execute(sa.text("DELETE FROM layer2_processing.m04_validation_observations"))

    indexes = {
        str(index["name"])
        for index in sa.inspect(bind).get_indexes(TABLE, schema=SCHEMA)
    }
    for name in ("run_id", "source_id", "asset_id", "severity"):
        op.alter_column(TABLE, name, nullable=False, schema=SCHEMA)
        index_name = f"ix_{TABLE}_{name}"
        if index_name not in indexes:
            op.create_index(index_name, TABLE, [name], schema=SCHEMA)


def downgrade() -> None:
    raise RuntimeError("Normalization observation lineage is enforced by roll-forward")
