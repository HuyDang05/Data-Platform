from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.domain.artifacts import CuratedArtifactVersion
from data_platform.layer3_storage.m01_curated_store.domain.integrity import (
    PageIdentity,
    PageReceipt,
)
from data_platform.layer3_storage.m01_curated_store.ports import (
    PageCommitResult,
    ReferenceValidationResult,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1


def _request() -> CuratedWriteRequestV1:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")
    return CuratedWriteRequestV1.model_validate(json.loads(path.read_text())["valid"])


class _References:
    valid = True

    def validate(self, **values: object) -> ReferenceValidationResult:
        ids = values["reference_ids"]
        assert isinstance(ids, tuple)
        return ReferenceValidationResult(self.valid, ids, None if self.valid else "REFERENCE_GAP")


class _Repository:
    def __init__(self) -> None:
        self.receipt: PageReceipt | None = None
        self.artifact: CuratedArtifactVersion | None = None
        self.commits = 0

    def get_page(self, identity: PageIdentity) -> PageReceipt | None:
        return self.receipt if self.receipt and self.receipt.identity == identity else None

    def get_artifact(self, *args: object) -> CuratedArtifactVersion | None:
        return self.artifact

    def commit_page(
        self,
        artifact: CuratedArtifactVersion,
        receipt: PageReceipt,
        request: CuratedWriteRequestV1,
        *,
        artifact_exists: bool | None = None,
        before_commit: Any = None,
    ) -> PageCommitResult:
        del request, artifact_exists
        self.artifact, self.receipt = artifact, receipt
        result = PageCommitResult(receipt.item_count, 0)
        if before_commit is not None:
            before_commit(result)  # the audit row joins the page transaction
        self.commits += 1
        return result


class _Audit:
    def __init__(self) -> None:
        self.events: list[Any] = []

    def append(self, event: object) -> None:
        self.events.append(event)


@pytest.mark.unit
def test_write_validates_references_commits_atomically_and_replays() -> None:
    repository, references, audit = _Repository(), _References(), _Audit()
    service = WriteCuratedPage(repository, references, audit, now=lambda: datetime.now(UTC))
    committed = service.execute(_request())
    replayed = service.execute(_request())
    assert committed.status == "COMMITTED" and committed.inserted_count == 1
    assert replayed.status == "UNCHANGED" and replayed.unchanged_count == 1
    assert repository.commits == 1 and len(audit.events) == 2


@pytest.mark.unit
def test_reference_gap_fails_closed_without_commit() -> None:
    repository, references = _Repository(), _References()
    references.valid = False
    result = WriteCuratedPage(repository, references, _Audit()).execute(_request())
    assert result.status == "FAILED" and result.error is not None
    assert result.error.code == "L3-M01-REFERENCE-GAP" and repository.commits == 0


@pytest.mark.unit
def test_existing_artifact_checksum_conflict_is_non_retryable() -> None:
    repository = _Repository()
    request = _request()
    repository.artifact = CuratedArtifactVersion(
        request.organization_id,
        request.artifact_id,
        request.artifact_version,
        "f" * 64,
        request.group_kind,
        request.producer_module,
        request.expected_item_count,
        "e" * 64,
    )
    result = WriteCuratedPage(repository, _References(), _Audit()).execute(request)
    assert result.status == "FAILED" and result.error is not None
    assert result.error.code == "L3-M01-INTEGRITY-CONFLICT"
