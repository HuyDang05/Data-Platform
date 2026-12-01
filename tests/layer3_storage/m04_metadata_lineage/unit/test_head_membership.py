from data_platform.layer3_storage.m04_metadata_lineage.domain.membership import (
    HeadCandidate,
    MaterializedHead,
    Membership,
    advance_head,
    project_membership,
)

H = "a" * 64


def _candidate(version: int, manifest_id: str) -> HeadCandidate:
    return HeadCandidate("org-a", "scope-a", manifest_id, version, H, f"receipt-{version}", H, True)


def test_late_v1_cannot_regress_v2_and_token_pins_snapshot() -> None:
    v2 = advance_head(None, _candidate(2, "manifest-2"))
    unchanged = advance_head(v2, _candidate(1, "manifest-1"))
    assert unchanged == v2
    assert MaterializedHead.parse_token(v2.token).manifest_version == 2


def test_membership_is_scope_local_and_shared_objects_remain_current() -> None:
    existing = (
        Membership("org-a", "scope-a", "shared", "CURRENT"),
        Membership("org-a", "scope-b", "shared", "CURRENT"),
        Membership("org-a", "scope-a", "removed", "CURRENT"),
    )
    projected = project_membership(existing, "org-a", "scope-a", {"shared"})
    assert Membership("org-a", "scope-a", "removed", "HISTORICAL") in projected
    assert Membership("org-a", "scope-b", "shared", "CURRENT") in projected
