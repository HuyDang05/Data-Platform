"""Layer-1 migration metadata and ownership tests."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.integration


def test_m01_revision_is_reversible_and_isolated() -> None:
    revision = Path("src/migrations/layer1/versions/l1m01_0001_source_registry.py").read_text()
    config = Path("src/migrations/alembic-layer1.ini").read_text()

    assert 'revision: str = "l1m01_0001"' in revision
    assert 'branch_labels: str | Sequence[str] | None = ("l1_m01",)' in revision
    assert "Base.metadata.create_all" in revision
    assert "Base.metadata.drop_all" in revision
    assert "version_table = alembic_version_layer1" in config
    assert "version_table_schema = layer1_integration" in config


def test_foundation_and_layer1_heads_remain_separate() -> None:
    foundation = Path("src/migrations/alembic.ini").read_text()
    layer1 = Path("src/migrations/alembic-layer1.ini").read_text()
    assert "%(here)s/versions" in foundation
    assert "%(here)s/layer1" in layer1
    assert foundation != layer1
