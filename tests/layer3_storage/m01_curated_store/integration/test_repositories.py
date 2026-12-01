from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(True, refs)


@pytest.mark.integration
def test_bulk_page_commit_replay_and_same_version_conflict(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    repository = SqlCuratedRepository(sqlite_session)
    service = WriteCuratedPage(
        repository, _References(), MemoryAuditAppender(), now=lambda: datetime.now(UTC)
    )
    committed = service.execute(write_request)
    replayed = service.execute(write_request)
    assert (committed.status, replayed.status) == ("COMMITTED", "UNCHANGED")
    assert (
        repository.get_artifact(
            write_request.organization_id,
            write_request.artifact_id,
            write_request.artifact_version,
        )
        is not None
    )
    conflicting = write_request.model_copy(
        update={
            "page_key": "page-conflict",
            "page_checksum": "9" * 64,
            "artifact_checksum": "8" * 64,
            "idempotency_key": "conflict-idempotency-key",
        }
    )
    result = service.execute(conflicting)
    assert result.status == "FAILED" and result.error is not None
    assert result.error.code == "L3-M01-INTEGRITY-CONFLICT"
