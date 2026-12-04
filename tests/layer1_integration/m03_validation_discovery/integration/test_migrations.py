import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory


@pytest.mark.integration
def test_layer1_migration_chain_has_one_m03_head() -> None:
    script = ScriptDirectory.from_config(Config("src/migrations/alembic-layer1.ini"))
    assert script.get_heads() == ["l1m03_0002"]
    revision = script.get_revision("l1m03_0002")
    assert revision is not None
    assert revision.down_revision == "l1m03_0001"
