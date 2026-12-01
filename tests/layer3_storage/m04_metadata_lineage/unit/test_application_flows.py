# ruff: noqa: ANN001, ANN201

from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer3_storage.m04_metadata_lineage.application.commands.record_page import (
    RecordPage,
)
from data_platform.layer3_storage.m04_metadata_lineage.application.commands.register_manifest import (
    RegisterManifest,
)
from data_platform.layer3_storage.m04_metadata_lineage.application.commands.resync_manifest import (
    ResyncManifest,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.checkpoints import LeaseFence
from data_platform.layer3_storage.m04_metadata_lineage.domain.errors import AuthorizationError
from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3_storage.m04_metadata_lineage.ports.store_writers import (
    StorePageCommand,
    StoreVerification,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.intake import (
    ManifestIntakeRequestV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.resync import ResyncCommandV1

H = "a" * 64
NOW = datetime(2026, 11, 20, tzinfo=UTC)


class Reader:
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        assert (organization_id, manifest_id, version, checksum) == ("org-a", "manifest-1", 1, H)
        return ManifestSnapshot(
            ManifestIdentity("org-a", "scope-a", "manifest-1", 1, H),
            "run-1",
            0,
            "PUBLISHED",
            "COMPLETE",
            "quality-1",
            H,
            (ManifestEntry("artifact-1", 1, "NORMALIZED_TEXT", H, True, True),),
        )


class Repository:
    def __init__(self) -> None:
        self.manifest = None
        self.jobs = {}
        self.checkpoints = {}
        self.resyncs = {}

    def get_manifest_slot(self, organization_id, scope_key, version):
        return self.manifest

    def get_job_for_manifest(self, organization_id, manifest_id, version, checksum):
        return next(iter(self.jobs.values()), None)

    def save_manifest_and_job(self, manifest, job):
        self.manifest = manifest
        self.jobs[job.job_id] = job
        return job

    def get_checkpoint(self, job_id, route_key):
        return self.checkpoints.get((job_id, route_key))

    def save_checkpoint(self, job_id, route_key, checkpoint):
        self.checkpoints[(job_id, route_key)] = checkpoint

    def save_resync(self, request):
        return self.resyncs.setdefault(request.idempotency_key, f"resync-{len(self.resyncs) + 1}")


class Authorizer:
    def __init__(self, allowed: bool) -> None:
        self.value = allowed

    def allowed(self, organization_id, principal_id, purpose_code, action):
        return self.value


class CrashAfterCommitStore:
    store_module = "L3-M01"

    def __init__(self) -> None:
        self.committed = False
        self.crash_once = True

    def verify_page(self, command):
        return StoreVerification(
            "L3-M01",
            "VERIFIED" if self.committed else "MISSING",
            command.expected_item_count if self.committed else 0,
            command.expected_item_root if self.committed else H,
        )

    def apply_page(self, command):
        self.committed = True
        if self.crash_once:
            self.crash_once = False
            raise RuntimeError("simulated ack loss")


def _intake(trigger: str) -> ManifestIntakeRequestV1:
    return ManifestIntakeRequestV1(
        organization_id="org-a",
        correlation_id=f"corr-{trigger}",
        trigger=trigger,
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=H,
    )


def test_event_and_resync_converge_on_one_logical_job() -> None:
    repository = Repository()
    use_case = RegisterManifest(Reader(), repository)
    assert use_case.execute(_intake("EVENT")).status == "REGISTERED"
    assert use_case.execute(_intake("RESYNC")).status == "UNCHANGED"
    assert len(repository.jobs) == 1


def test_unknown_store_commit_is_verified_before_retry() -> None:
    repository = Repository()
    store = CrashAfterCommitStore()
    command = StorePageCommand("org-a", "route-1", 7, H, 700, H)
    lease = LeaseFence.acquire(None, "worker-a", NOW, timedelta(minutes=1))
    use_case = RecordPage(repository)
    with pytest.raises(RuntimeError, match="ack loss"):
        use_case.execute("job-1", command, store, lease, NOW)
    checkpoint = use_case.execute("job-1", command, store, lease, NOW)
    assert checkpoint.page_number == 7


def test_unauthorized_resync_fails_before_persistence() -> None:
    repository = Repository()
    command = ResyncCommandV1(
        organization_id="org-a",
        correlation_id="corr-1",
        principal_id="operator",
        purpose_code="RECOVER",
        reason_code="MISSED_EVENT",
        mode="REPAIR",
        manifest_id="manifest-1",
        idempotency_key="key-1",
    )
    with pytest.raises(AuthorizationError):
        ResyncManifest(repository, Authorizer(False)).execute(command)
    assert repository.resyncs == {}
