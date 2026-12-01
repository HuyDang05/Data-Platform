"""M08 may list one content-addressed artifact once per source; M04 merges identical copies."""

import pytest

from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.adapters.m08_manifest import (
    merge_identical_entries,
)

pytestmark = pytest.mark.unit


def _entry(source: str, checksum: str = "a" * 64, accepted: bool = True) -> ManifestEntry:
    return ManifestEntry(
        "semantic-1", 1, "SEMANTIC_ARTIFACTS", checksum, accepted, True, "L2-M06",
        (source,), ("evidence-1",),
    )  # fmt: skip


def _snapshot(entries: tuple[ManifestEntry, ...]) -> ManifestSnapshot:
    return ManifestSnapshot(
        ManifestIdentity("org", "scope", "m1", 1, "c" * 64),
        "run-1", 0, "PUBLISHED", "COMPLETE", "quality-1", "d" * 64, entries,
    )  # fmt: skip


def test_identical_copies_merge_with_the_union_of_their_source_references() -> None:
    merged = merge_identical_entries((_entry("src-a"), _entry("src-b"), _entry("src-a")))
    assert len(merged) == 1
    assert merged[0].source_reference_ids == ("src-a", "src-b")
    assert merged[0].evidence_reference_ids == ("evidence-1",)
    assert len(_snapshot(merged).entries) == 1


@pytest.mark.parametrize(
    "other", [_entry("src-b", checksum="b" * 64), _entry("src-b", accepted=False)]
)
def test_copies_that_disagree_are_kept_and_still_rejected(other: ManifestEntry) -> None:
    merged = merge_identical_entries((_entry("src-a"), other))
    assert len(merged) == 2
    with pytest.raises(ValueError, match="DUPLICATE_MANIFEST_ENTRY"):
        _snapshot(merged)
