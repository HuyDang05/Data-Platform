import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import SnapshotUnavailable
from data_platform.layer4_access.m01_unified_access.domain.snapshots import (
    SnapshotBinding,
    SnapshotSet,
)


def _binding(scope: str, version: int = 1) -> SnapshotBinding:
    return SnapshotBinding("org", scope, f"m-{scope}", version, "a" * 64, f"r-{scope}", "b" * 64)


def test_snapshot_set_requires_exact_unique_scope_bindings() -> None:
    value = SnapshotSet.exact(("a", "b"), (_binding("b"), _binding("a")))
    assert tuple(item.scope_key for item in value.bindings) == ("a", "b")
    assert len(value.root) == 64
    with pytest.raises(SnapshotUnavailable):
        SnapshotSet.exact(("a", "b"), (_binding("a"),))
