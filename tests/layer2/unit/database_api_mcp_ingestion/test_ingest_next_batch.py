from pathlib import Path

import pytest

from data_platform.layer2.database_api_mcp_ingestion.application import (
    ConsumeStep,
    IngestNextBatch,
    ReadRawBatch,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.content import (
    LocalRawContentStore,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.policy_catalog import (
    StaticIngestionPolicyCatalog,
)
from data_platform.layer2.database_api_mcp_ingestion.public.v1 import RawEnvelopeBatchReadRequestV1
from tests.layer2.fixtures.database_api_mcp_ingestion.builders import (
    FakeReader,
    FixedClock,
    SequentialIds,
    command,
    page,
)


@pytest.mark.unit
def test_ingest_commit_resume_and_public_read_are_idempotent(tmp_path: Path) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    intake = ConsumeStep(uow, FixedClock(), ids)(command())
    reader = FakeReader([page()])
    content = LocalRawContentStore(tmp_path)
    ingest = IngestNextBatch(
        uow, reader, content, StaticIngestionPolicyCatalog(), FixedClock(), ids
    )
    first = ingest("acme-data", intake.session_id)
    duplicate = ingest("acme-data", intake.session_id)
    assert first.batch_reference_id == duplicate.batch_reference_id
    assert duplicate.duplicate and len(reader.calls) == 1
    binding = uow.store.get_binding("acme-data", intake.session_id)
    receipt = uow.store.get_batch_by_artifact("acme-data", first.artifact_id)
    assert binding is not None and receipt is not None
    batch = ReadRawBatch(uow, content)(
        RawEnvelopeBatchReadRequestV1(
            organization_id="acme-data",
            artifact_id=first.artifact_id,
            artifact_checksum=receipt.content_checksum,
            manifest_id=binding.manifest_id,
            manifest_version=binding.manifest_version,
            asset_id=binding.asset_id,
        )
    )
    assert batch.envelopes[0].raw_document.entries
    assert batch.envelopes[0].raw_document.entries[0].key == "_id"


@pytest.mark.unit
def test_two_pages_resume_from_last_committed_cursor(tmp_path: Path) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    intake = ConsumeStep(uow, FixedClock(), ids)(command())
    reader = FakeReader([page(cursor="opaque-next"), page(identifier="C-002")])
    ingest = IngestNextBatch(
        uow,
        reader,
        LocalRawContentStore(tmp_path),
        StaticIngestionPolicyCatalog(),
        FixedClock(),
        ids,
    )
    assert not ingest("acme-data", intake.session_id).terminal
    assert ingest("acme-data", intake.session_id).terminal
    assert reader.calls == [None, "opaque-next"]
