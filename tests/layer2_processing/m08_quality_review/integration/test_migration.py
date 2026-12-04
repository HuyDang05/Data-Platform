from pathlib import Path

import pytest

from data_platform.layer2_processing.m08_quality_review.infrastructure.db.models import Base

pytestmark = pytest.mark.integration


def test_m08_metadata_has_tenant_keys_constraints_indexes_and_no_cascade_foreign_keys() -> None:
    tables = tuple(Base.metadata.tables.values())
    assert len(tables) == 20
    assert all(table.name.startswith("m08_") for table in tables)
    for table in tables:
        assert {column.name for column in table.primary_key.columns} == {
            "organization_id",
            "identity",
        }
        assert table.indexes
        assert not table.foreign_keys


def test_forward_migration_is_chained_after_m07() -> None:
    text = Path(
        "src/migrations/layer2/versions/l2m08_0001_quality_review_publication.py"
    ).read_text()
    assert 'down_revision: str | Sequence[str] | None = "l2m07_0001"' in text
    assert "m08_" in text
