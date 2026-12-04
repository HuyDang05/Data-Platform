from pathlib import Path

import pytest


@pytest.mark.security
def test_migration_grants_reader_only_the_safe_current_view() -> None:
    source = Path("src/migrations/layer3/curated/versions/l3m01_0001_curated_core.py").read_text()
    assert "GRANT SELECT ON layer3_curated.m01_current_memberships TO l3_m01_reader" in source
    assert "GRANT SELECT, INSERT, UPDATE" in source and "TO l3_m01_writer" in source
    assert "GRANT SELECT ON ALL TABLES" not in source
