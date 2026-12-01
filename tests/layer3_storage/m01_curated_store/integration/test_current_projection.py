import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application.commands.apply_visibility import (
    ApplyVisibility,
)
from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.cursors import CursorCodec
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.projections import (
    SqlCuratedProjectionReader,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedVisibilityCommandV1,
    CuratedWriteRequestV1,
)

SHA = "a" * 64


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(True, refs)


@pytest.mark.integration
def test_verified_manifest_activation_current_read_and_replay(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    repository = SqlCuratedRepository(sqlite_session)
    write = WriteCuratedPage(repository, _References(), MemoryAuditAppender())
    assert write.execute(write_request).status == "COMMITTED"
    command = CuratedVisibilityCommandV1(
        command_id="command-1",
        command_checksum=SHA,
        organization_id=write_request.organization_id,
        correlation_id="corr-vis",
        action="ACTIVATE_HEAD",
        scope_key=write_request.scope_key,
        manifest_id=write_request.manifest_id,
        manifest_version=write_request.manifest_version,
        manifest_checksum=write_request.manifest_checksum,
        receipt_id="receipt-1",
        receipt_checksum=SHA,
        expected_projection_version=0,
        issued_at=datetime.now(UTC),
    )
    visibility = ApplyVisibility(repository)
    applied = visibility.execute(command)
    assert applied.status == "APPLIED"
    assert visibility.execute(command).status == "UNCHANGED"

    example_path = Path("specs/l3-m01-curated-store/contracts/examples/curated-read-v1.json")
    values = json.loads(example_path.read_text())["current"]
    values["organization_id"] = write_request.organization_id
    values["visibility"] = {
        "mode": "CURRENT",
        "scope_key": write_request.scope_key,
        "manifest_id": write_request.manifest_id,
        "manifest_version": write_request.manifest_version,
        "manifest_checksum": write_request.manifest_checksum,
        "receipt_id": command.receipt_id,
        "receipt_checksum": command.receipt_checksum,
        "projection_version": applied.projection_version,
    }
    values["authorization"]["data_scopes"] = [write_request.scope_key]
    values["query"] = {"query_kind": "LIST_RECORDS", "collection": "customers"}
    request = CuratedReadRequestV1.model_validate(values)
    page = SqlCuratedProjectionReader(sqlite_session, CursorCodec(b"k" * 32)).read(request)
    assert len(page.items) == 1 and page.items[0].membership.state == "CURRENT"
