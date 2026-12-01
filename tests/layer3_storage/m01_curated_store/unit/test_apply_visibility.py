from datetime import UTC, datetime

import pytest

from data_platform.layer3_storage.m01_curated_store.application.commands.apply_visibility import (
    ApplyVisibility,
)
from data_platform.layer3_storage.m01_curated_store.domain.membership import (
    ManifestBinding,
    ObjectMembership,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedVisibilityCommandV1

SHA = "a" * 64


def _manifest(version: int = 1) -> ManifestBinding:
    return ManifestBinding(
        "org-1",
        "scope-1",
        f"manifest-{version}",
        version,
        SHA,
        "PUBLISHED",
        "COMPLETE",
        "route-1",
        datetime.now(UTC),
        "corr-1",
    )


def _command(
    version: int = 1, expected: int = 0, action: str = "ACTIVATE_HEAD"
) -> CuratedVisibilityCommandV1:
    return CuratedVisibilityCommandV1(
        command_id=f"command-{version}-{action}",
        command_checksum=SHA,
        organization_id="org-1",
        correlation_id="corr-1",
        action=action,
        scope_key="scope-1",
        manifest_id=f"manifest-{version}",
        manifest_version=version,
        manifest_checksum=SHA,
        receipt_id="receipt-1",
        receipt_checksum=SHA,
        expected_projection_version=expected,
        issued_at=datetime.now(UTC),
    )


class _Repository:
    def __init__(self) -> None:
        self.projection = None
        self.manifest = _manifest()
        self.verified = True
        self.memberships = (
            ObjectMembership(self.manifest, "ENTITY", "customer-1", 1, "artifact-1", 1),
        )
        self.results: dict[tuple[str, str], object] = {}

    def get_projection(self, organization_id: str, scope_key: str) -> object:
        del organization_id, scope_key
        return self.projection

    def get_manifest(self, *args: object) -> ManifestBinding:
        return self.manifest

    def is_manifest_verified(self, *args: object) -> bool:
        return self.verified

    def list_memberships(self, *args: object) -> tuple[ObjectMembership, ...]:
        return self.memberships

    def apply_projection(
        self, projection: object, memberships: tuple[ObjectMembership, ...], **keys: str
    ) -> None:
        self.projection, self.memberships = projection, memberships
        self.results[(keys["command_id"], keys["command_checksum"])] = True

    def get_command_result(self, command_id: str, command_checksum: str) -> object | None:
        return self.results.get((command_id, command_checksum))


@pytest.mark.unit
def test_completed_verified_manifest_activates_and_exact_replay_is_unchanged() -> None:
    repository = _Repository()
    service = ApplyVisibility(repository)
    applied = service.execute(_command())
    replay = service.execute(_command())
    assert applied.status == "APPLIED" and applied.changed_membership_count == 1
    assert replay.status == "UNCHANGED" and replay.projection_version == 1


@pytest.mark.unit
def test_unverified_manifest_and_stale_cas_do_not_mutate() -> None:
    repository = _Repository()
    repository.verified = False
    not_ready = ApplyVisibility(repository).execute(_command())
    assert not_ready.status == "FAILED" and repository.projection is None
    repository.verified = True
    stale = ApplyVisibility(repository).execute(_command(expected=2))
    assert stale.status == "FAILED" and repository.projection is None
