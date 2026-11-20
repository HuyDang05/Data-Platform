from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from data_platform.layer3.curated_store.infrastructure.db.models import Base


@pytest.mark.integration
def test_independent_head_and_repeatable_metadata_creation() -> None:
    script = ScriptDirectory.from_config(Config("alembic-layer3-curated.ini"))
    assert script.get_heads() == ["l3m01_0001"]
    assert all(table.schema == "layer3_curated" for table in Base.metadata.tables.values())
    engine = create_engine("sqlite://")
    with engine.connect().execution_options(
        schema_translate_map={"layer3_curated": None}
    ) as connection:
        Base.metadata.create_all(connection, checkfirst=True)
        Base.metadata.create_all(connection, checkfirst=True)
    engine.dispose()


@pytest.mark.integration
def test_core_revision_has_roles_views_constraints_and_no_destructive_downgrade() -> None:
    source = Path("migrations/layer3/curated/versions/l3m01_0001_curated_core.py").read_text()
    for token in (
        "l3_m01_writer",
        "l3_m01_reader",
        "m01_current_memberships",
        "Base.metadata.create_all",
        "forward correction",
        "raise RuntimeError",
    ):
        assert token in source
