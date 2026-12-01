import pytest

from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
    Omission,
    RegistrationDecision,
    compare_registration,
)

H = "a" * 64


def _manifest(checksum: str = H) -> ManifestSnapshot:
    return ManifestSnapshot(
        identity=ManifestIdentity("org-a", "scope-a", "manifest-1", 1, checksum),
        root_run_id="run-1",
        generation=0,
        lifecycle="PUBLISHED",
        completeness="PARTIAL",
        quality_report_id="quality-1",
        lineage_root=H,
        entries=(ManifestEntry("artifact-1", 1, "NORMALIZED_TEXT", H, True, True),),
        omissions=(Omission("NORMALIZED_TEXT", "pending-1", "REVIEW_PENDING", 332, H),),
    )


def test_replay_is_unchanged_and_alternate_checksum_conflicts() -> None:
    assert compare_registration(_manifest(), _manifest()) == RegistrationDecision.UNCHANGED
    assert compare_registration(_manifest(), _manifest("b" * 64)) == RegistrationDecision.CONFLICT


def test_only_accepted_applicable_entries_are_materializable() -> None:
    manifest = _manifest()
    assert manifest.materializable_entries == manifest.entries
    assert manifest.omission_count == 332
    assert len(manifest.entry_root) == 64


def test_unknown_group_fails_closed() -> None:
    with pytest.raises(ValueError, match="UNKNOWN_GROUP_KIND"):
        ManifestEntry("artifact-1", 1, "RAW", H, True, True)
