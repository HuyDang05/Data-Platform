from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application.commands.apply_visibility import (
    ApplyVisibility,
)
from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.domain.integrity import PageIdentity
from data_platform.layer3_storage.m01_curated_store.domain.membership import (
    CurrentScopeProjection,
    ObjectMembership,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import (
    AuditEvent,
    ReferenceValidationResult,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedVisibilityCommandV1,
    CuratedWriteRequestV1,
)

SHA = "a" * 64


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(True, refs)


class _CrashAfterCommitAudit(MemoryAuditAppender):
    def __init__(self) -> None:
        super().__init__()
        self.crash = True

    def append(self, event: AuditEvent) -> None:
        if self.crash:
            self.crash = False
            raise RuntimeError("injected crash after page commit")
        super().append(event)


@pytest.mark.integration
def test_resume_after_commit_before_ack_has_same_root_and_zero_duplicates(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    repository = SqlCuratedRepository(sqlite_session)
    audit = _CrashAfterCommitAudit()
    service = WriteCuratedPage(repository, _References(), audit)
    crashed_result = service.execute(write_request)
    resumed = service.execute(write_request)
    assert crashed_result.status == "FAILED"
    assert resumed.status == "UNCHANGED"
    assert resumed.inserted_count == 0 and resumed.unchanged_count == 1
    stored = repository.get_page(
        PageIdentity(
            write_request.organization_id,
            write_request.manifest_id,
            write_request.manifest_version,
            write_request.group_kind,
            write_request.artifact_id,
            write_request.artifact_version,
            write_request.page_key,
        )
    )
    assert stored is not None
    assert stored.item_root == resumed.item_root
    assert stored.item_count == len(write_request.items)


class _CrashAfterVisibilityCommit(SqlCuratedRepository):
    def __init__(self, session: Session) -> None:
        super().__init__(session)
        self.crash = True

    def apply_projection(
        self,
        projection: CurrentScopeProjection,
        memberships: tuple[ObjectMembership, ...],
        *,
        command_id: str,
        command_checksum: str,
    ) -> None:
        super().apply_projection(
            projection,
            memberships,
            command_id=command_id,
            command_checksum=command_checksum,
        )
        if self.crash:
            self.crash = False
            raise RuntimeError("injected crash after visibility commit")


@pytest.mark.integration
def test_visibility_replay_after_commit_is_unchanged(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    repository = _CrashAfterVisibilityCommit(sqlite_session)
    writer = WriteCuratedPage(repository, _References(), MemoryAuditAppender())
    assert writer.execute(write_request).status == "COMMITTED"
    command = CuratedVisibilityCommandV1(
        command_id="visibility-recovery",
        command_checksum=SHA,
        organization_id=write_request.organization_id,
        correlation_id="corr-recovery",
        action="ACTIVATE_HEAD",
        scope_key=write_request.scope_key,
        manifest_id=write_request.manifest_id,
        manifest_version=write_request.manifest_version,
        manifest_checksum=write_request.manifest_checksum,
        receipt_id="receipt-recovery",
        receipt_checksum=SHA,
        expected_projection_version=0,
        issued_at=datetime.now(UTC),
    )
    first = ApplyVisibility(repository).execute(command)
    replay = ApplyVisibility(repository).execute(command)
    assert first.status == "FAILED"
    assert replay.status == "UNCHANGED" and replay.projection_version == 1
