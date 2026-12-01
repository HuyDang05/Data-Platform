"""Durable M05 review decisions and scope declarations; M06 registry and payloads.

Adds only new organization-scoped safe-payload tables:

* ``m05_review_decisions`` - operator approve/reject decisions for M05
  review requirements (one current decision per candidate);
* ``m05_scope_declarations`` - collections declared outside the entity model,
  previously held only in each process's memory;
* ``m06_registry`` - approved M06 context, policy and schema bindings;
* ``m06_payloads`` - small derived semantic values referenced by artifacts.

Revision ID: l2w5_0001
Revises: l2c_0002
"""

from collections.abc import Sequence

from alembic import op

revision: str = "l2w5_0001"
down_revision: str | Sequence[str] | None = "l2c_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import (
        Base as ResolutionBase,
    )
    from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.models import (
        Base as SemanticBase,
    )

    bind = op.get_bind()
    for metadata in (ResolutionBase.metadata, SemanticBase.metadata):
        for table in metadata.sorted_tables:
            table.create(bind=bind, checkfirst=True)


def downgrade() -> None:
    raise RuntimeError("review and semantic history is preserved by roll-forward migrations")
