import gzip
from pathlib import Path

from data_platform.layer5_management.m01_management_gateway.caching.derived_cache import (
    DerivedCache,
)


def test_values_survive_a_restart_and_are_scoped_per_kind_and_organization(tmp_path: Path) -> None:
    first = DerivedCache(tmp_path)
    first.put_many("m05-batch-summary", "org-a", {"batch-1:abc": {"snapshot_count": 3}})
    first.put_many("m05-batch-summary", "org-a", {"batch-2:def": {"snapshot_count": 5}})

    restarted = DerivedCache(tmp_path)
    assert restarted.get("m05-batch-summary", "org-a", "batch-1:abc") == {"snapshot_count": 3}
    assert restarted.get("m05-batch-summary", "org-a", "batch-2:def") == {"snapshot_count": 5}
    assert restarted.get("m05-batch-summary", "org-b", "batch-1:abc") is None
    assert restarted.get("m06-head-columns", "org-a", "batch-1:abc") is None
    assert not list(tmp_path.glob("*.tmp"))


def test_corrupt_file_is_ignored_and_memory_only_mode_writes_nothing(tmp_path: Path) -> None:
    (tmp_path / "m06-head-columns-org-a.json.gz").write_bytes(gzip.compress(b"{not json"))
    cache = DerivedCache(tmp_path)
    assert cache.get("m06-head-columns", "org-a", "x") is None
    cache.put_many("m06-head-columns", "org-a", {"x": ["s", "o", "c"]})
    assert DerivedCache(tmp_path).get("m06-head-columns", "org-a", "x") == ["s", "o", "c"]

    memory = DerivedCache(None)
    memory.put_many("kind", "org", {"k": 1})
    assert memory.get("kind", "org", "k") == 1
