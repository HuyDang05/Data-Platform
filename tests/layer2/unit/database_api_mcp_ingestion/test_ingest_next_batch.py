import math
from pathlib import Path
from uuid import UUID

import pytest

from data_platform.layer2.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2.database_api_mcp_ingestion.application import (
    ConsumeStep,
    IngestNextBatch,
    ReadRawBatch,
    ReadRawCollectionPage,
    ResolveRawCollectionReference,
    TerminalizeCollection,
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
from data_platform.layer2.database_api_mcp_ingestion.ports.asset_reader import (
    StructuredPage,
    StructuredPageRecord,
)
from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionResolveRequestV1,
)
from tests.layer2.fixtures.database_api_mcp_ingestion.builders import (
    FakeReader,
    FixedClock,
    SequentialIds,
    command,
    customer_document,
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


@pytest.mark.unit
def test_fresh_effect_reads_its_own_first_page_instead_of_reusing_old_checkpoint(
    tmp_path: Path,
) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    clock = FixedClock()
    original_command = command()
    original = ConsumeStep(uow, clock, ids)(original_command)
    reader = FakeReader([page(cursor="old-next"), page(identifier="C-002")])
    ingest = IngestNextBatch(
        uow,
        reader,
        LocalRawContentStore(tmp_path),
        StaticIngestionPolicyCatalog(),
        clock,
        ids,
    )
    assert not ingest("acme-data", original.session_id).terminal

    fresh_context = original_command.context.model_copy(
        update={
            "run_id": UUID("00000000-0000-4000-8000-000000006211"),
            "step_run_id": UUID("00000000-0000-4000-8000-000000006212"),
        }
    )
    fresh_command = original_command.model_copy(
        update={
            "command_id": UUID("00000000-0000-4000-8000-000000006213"),
            "semantic_effect_key": "f" * 64,
            "context": fresh_context,
        }
    )
    fresh = ConsumeStep(uow, clock, ids)(fresh_command)

    result = ingest("acme-data", fresh.session_id)

    assert result.terminal
    assert reader.calls == [None, None]
    checkpoint = uow.store.get_checkpoint("acme-data", fresh.session_id)
    assert checkpoint is not None and checkpoint.sequence == 1


@pytest.mark.unit
def test_terminal_collection_root_covers_every_ordered_page_and_is_idempotent(
    tmp_path: Path,
) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    clock = FixedClock()
    intake = ConsumeStep(uow, clock, ids)(command())
    reader = FakeReader([page(cursor="opaque-next"), page(identifier="C-002")])
    content = LocalRawContentStore(tmp_path)
    ingest = IngestNextBatch(uow, reader, content, StaticIngestionPolicyCatalog(), clock, ids)
    ingest("acme-data", intake.session_id)
    ingest("acme-data", intake.session_id)
    terminalize = TerminalizeCollection(uow)
    root = terminalize("acme-data", intake.session_id, now=clock.now())
    duplicate = terminalize("acme-data", intake.session_id, now=clock.now())
    assert duplicate == root
    assert root.page_count == 2
    assert root.total_record_count == 2
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=root.root_reference_id,
        artifact_kind="RAW_ENVELOPE_COLLECTION",
        artifact_version=1,
        checksum_sha256=root.root_checksum,
    )
    reference = ResolveRawCollectionReference(uow)(
        RawEnvelopeCollectionResolveRequestV1(organization_id="acme-data", artifact=artifact)
    )
    collection_page = ReadRawCollectionPage(uow)(
        RawEnvelopeCollectionPageRequestV1(
            organization_id="acme-data",
            root_reference_id=root.root_reference_id,
            root_checksum=root.root_checksum,
            max_pages=1,
        )
    )
    assert reference.total_record_count == 2
    assert [item.batch_sequence for item in collection_page.pages] == [1]
    assert collection_page.next_cursor == "1"


@pytest.mark.unit
@pytest.mark.parametrize("record_count", [0, 1, 500, 501, 1000, 1001, 2500])
def test_collection_root_count_matrix_is_lossless_and_deterministic(
    tmp_path: Path, record_count: int
) -> None:
    pages: list[StructuredPage] = []
    page_count = max(1, math.ceil(record_count / 500))
    for page_index in range(page_count):
        start = page_index * 500
        end = min(record_count, start + 500)
        records = tuple(
            StructuredPageRecord(
                ordinal=index - start,
                document=customer_document(f"C-{index:06d}"),
                raw_bson_size=96,
                provider_checksum="b" * 64,
            )
            for index in range(start, end)
        )
        next_cursor = f"cursor-{page_index + 1}" if page_index + 1 < page_count else None
        pages.append(
            StructuredPage(
                batch_id=f"{page_index + 1:064x}",
                records=records,
                raw_bson_bytes=96 * len(records),
                next_cursor=next_cursor,
                checkpoint=next_cursor or "EOF:" + "c" * 60,
                source_observed_at=FixedClock().now(),
                observation_mode="BATCH_OBSERVED",
                observation_boundary=f"mongodb-operation-time:{page_index + 1}",
                provider_checksum="d" * 64,
                complete=True,
            )
        )
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    clock = FixedClock()
    intake = ConsumeStep(uow, clock, ids)(command())
    ingest = IngestNextBatch(
        uow,
        FakeReader(pages),
        LocalRawContentStore(tmp_path),
        StaticIngestionPolicyCatalog(),
        clock,
        ids,
    )
    terminal = False
    while not terminal:
        terminal = ingest("acme-data", intake.session_id).terminal
    root = TerminalizeCollection(uow)("acme-data", intake.session_id, now=clock.now())
    assert root.page_count == page_count
    assert root.total_record_count == record_count
    assert [item.sequence for item in uow.store.list_batches("acme-data", intake.session_id)] == (
        list(range(1, page_count + 1))
    )
