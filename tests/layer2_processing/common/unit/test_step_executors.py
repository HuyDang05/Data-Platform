import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    BsonEntryV1,
    BsonValueV1,
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeBatchV1,
    RawEnvelopeCollectionPageV1,
    RawEnvelopeCollectionReferenceV1,
    RawEnvelopeV1,
)
from data_platform.layer2_processing.m03_document_extraction.infrastructure.content import (
    LocalDocumentArtifactStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.composition import (
    CleaningNormalizationGate,
    build_cleaning_normalization_composition,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.policy_catalog import (
    build_development_policy_catalog,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
)
from data_platform.layer2_processing.wiring.executors import (
    MongoNormalizationExecutor,
    _bson_pointer,
)

ROOT = Path(__file__).resolve().parents[4]
NOW = datetime(2026, 10, 26, tzinfo=UTC)


def test_m04_json_pointer_resolves_nested_escaped_keys_and_array_indexes() -> None:
    root = BsonValueV1(
        type="DOCUMENT",
        entries=(
            BsonEntryV1(
                key="profile/name",
                value=BsonValueV1(
                    type="ARRAY",
                    values=(BsonValueV1(type="STRING", value="first"),),
                ),
            ),
        ),
    )
    assert _bson_pointer(root, "/profile~1name/0", max_depth=2) == BsonValueV1(
        type="STRING", value="first"
    )
    with pytest.raises(ValueError, match="MAX-FIELD-DEPTH"):
        _bson_pointer(root, "/profile~1name/0", max_depth=1)


class CollectionIngestion:
    def __init__(
        self,
        reference: RawEnvelopeCollectionReferenceV1,
        descriptors: tuple[RawEnvelopeBatchReferenceV1, ...],
        batches: dict[UUID, RawEnvelopeBatchV1],
    ) -> None:
        self.reference = reference
        self.descriptors = descriptors
        self.batches = batches

    def resolve_raw_collection_reference(
        self, _request: object
    ) -> RawEnvelopeCollectionReferenceV1:
        return self.reference

    def read_raw_collection_page(self, _request: object) -> RawEnvelopeCollectionPageV1:
        return RawEnvelopeCollectionPageV1(
            organization_id=self.reference.organization_id,
            root_reference_id=self.reference.root_reference_id,
            root_checksum=self.reference.ordered_page_root_checksum,
            pages=self.descriptors,
        )

    def read_raw_batch(self, request: object) -> RawEnvelopeBatchV1:
        return self.batches[request.artifact_id]  # type: ignore[attr-defined]


def _artifact(identifier: int, kind: str, checksum: str) -> ImmutableArtifactReferenceV1:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(f"00000000-0000-4000-8000-{identifier:012d}"),
        artifact_kind=kind,
        artifact_version=1,
        checksum_sha256=checksum,
    )


def _descriptor(
    sequence: int,
    count: int,
    artifact: ImmutableArtifactReferenceV1,
) -> RawEnvelopeBatchReferenceV1:
    return RawEnvelopeBatchReferenceV1(
        organization_id="org-gold",
        run_id=UUID("00000000-0000-4000-8000-000000006001"),
        step_run_id=UUID("00000000-0000-4000-8000-000000006104"),
        source_id=UUID("018f0000-0000-7000-8000-000000000001"),
        config_version_id=UUID("018f0000-0000-7000-8000-000000000002"),
        manifest_id=UUID("018f0000-0000-7000-8000-000000000003"),
        manifest_version=1,
        reference_id=UUID("018f0000-0000-7000-8000-000000000004"),
        asset_id="mongodb:gold_crm.customers",
        batch_reference_id=UUID(f"00000000-0000-4000-8001-{sequence:012d}"),
        batch_sequence=sequence,
        artifact=artifact,
        record_count=count,
        canonical_size_bytes=count * 100,
        batch_checksum=artifact.checksum_sha256,
        checkpoint_reference_id=UUID(f"00000000-0000-4000-8002-{sequence:012d}"),
        source_observed_from=NOW,
        source_observed_to=NOW,
    )


@pytest.mark.parametrize("record_count", [501, 1001])
def test_m04_consumes_every_collection_record_across_output_pages(
    tmp_path: Path, record_count: int
) -> None:
    envelope_value = json.loads(
        (ROOT / "specs/l2-m02-ingestion/contracts/examples/raw-envelope-v1.json").read_text(
            encoding="utf-8"
        )
    )
    envelope_value["organization_id"] = "org-gold"
    base = RawEnvelopeV1.model_validate(envelope_value)
    base = base.model_copy(
        update={
            "raw_document": base.raw_document.model_copy(
                update={
                    "entries": (base.raw_document.entries or ())
                    + (
                        BsonEntryV1(
                            key="customerId", value=BsonValueV1(type="STRING", value="C-001")
                        ),
                        BsonEntryV1(
                            key="emailAddress",
                            value=BsonValueV1(type="STRING", value="same@example.com"),
                        ),
                        BsonEntryV1(
                            key="phone", value=BsonValueV1(type="STRING", value="0912345678")
                        ),
                    )
                }
            )
        }
    )
    envelopes = tuple(
        base.model_copy(
            update={
                "record_id": f"{index:064x}",
                "record_checksum": f"{index + 1:064x}",
                "batch_sequence": index // 500 + 1,
            }
        )
        for index in range(record_count)
    )
    page_count = (record_count + 499) // 500
    artifacts = tuple(
        _artifact(6200 + sequence, "RAW_ENVELOPE_BATCH", f"{sequence:064x}")
        for sequence in range(1, page_count + 1)
    )
    descriptors = tuple(
        _descriptor(sequence, min(500, record_count - (sequence - 1) * 500), artifact)
        for sequence, artifact in enumerate(artifacts, start=1)
    )
    collection_artifact = _artifact(6299, "RAW_ENVELOPE_COLLECTION", "9" * 64)
    collection = RawEnvelopeCollectionReferenceV1(
        organization_id="org-gold",
        run_id=UUID("00000000-0000-4000-8000-000000006001"),
        step_run_id=UUID("00000000-0000-4000-8000-000000006104"),
        source_id=descriptors[0].source_id,
        config_version_id=descriptors[0].config_version_id,
        manifest_id=descriptors[0].manifest_id,
        manifest_version=1,
        reference_id=descriptors[0].reference_id,
        asset_id=descriptors[0].asset_id,
        session_id=UUID("00000000-0000-4000-8003-000000000001"),
        root_reference_id=UUID("00000000-0000-4000-8003-000000000002"),
        artifact=collection_artifact,
        page_count=page_count,
        total_record_count=record_count,
        total_canonical_size_bytes=record_count * 100,
        first_page_sequence=1,
        last_page_sequence=page_count,
        source_observed_from=NOW,
        source_observed_to=NOW,
        terminal_checkpoint_reference_id=UUID("00000000-0000-4000-8003-000000000003"),
        ordered_page_root_checksum=collection_artifact.checksum_sha256,
    )
    ingestion = CollectionIngestion(
        collection,
        descriptors,
        {
            artifact.artifact_id: RawEnvelopeBatchV1(
                artifact_id=artifact.artifact_id,
                checksum_sha256=artifact.checksum_sha256,
                envelopes=envelopes[index * 500 : (index + 1) * 500],
            )
            for index, artifact in enumerate(artifacts)
        },
    )
    normalization_uow = InMemoryUnitOfWorkFactory()
    normalization = build_cleaning_normalization_composition(
        CleaningNormalizationGate(True, True, True, "development"),
        local_content_root=tmp_path / "normalization",
        uow_factory=normalization_uow,
    )
    command_value = json.loads(
        (
            ROOT
            / "specs/l2-m01-processing-workflow/contracts/examples"
            / "processing-step-command-v1.json"
        ).read_text(encoding="utf-8")
    )
    command_value["context"]["deadline_at"] = "2026-12-31T00:00:00Z"
    command_value["lease_expires_at"] = "2026-12-30T00:00:00Z"
    command_value["input_artifacts"] = [collection_artifact.model_dump(mode="json")]
    command = ProcessingStepCommandV1.model_validate(command_value)

    executor = MongoNormalizationExecutor(
        ingestion,
        normalization,
        normalization_uow,
        LocalDocumentArtifactStore(tmp_path / "documents"),
        build_development_policy_catalog("org-gold"),
    )
    status = executor(command)

    output = status.output_artifacts[0]
    output_counts: list[int] = []
    cursor: str | None = None
    while True:
        page = normalization.read_normalized_page(
            NormalizationBatchReadRequestV1(
                organization_id="org-gold",
                consumer_module="L2-M05",
                batch_id=output.artifact_id,
                root_checksum=output.checksum_sha256,
                cursor=cursor,
            )
        )
        output_counts.append(len(page.outputs))
        cursor = page.next_cursor
        if cursor is None:
            break
    assert output_counts == [500] * (page_count - 1) + [1]
    assert sum(output_counts) == record_count
    first_output = normalization.read_normalized_page(
        NormalizationBatchReadRequestV1(
            organization_id="org-gold",
            consumer_module="L2-M05",
            batch_id=output.artifact_id,
            root_checksum=output.checksum_sha256,
        )
    ).outputs[0]
    assert first_output.policy_binding.mapping_policy_id.startswith("development-")
    assert {field.canonical_path for field in first_output.fields} >= {
        "/source_id",
        "/name",
        "/active",
        "/score",
        "/tags",
    }
    records_per_unit = 500 // len(first_output.fields)
    expected_units = (record_count + records_per_unit - 1) // records_per_unit
    assert len(normalization_uow.store.units) == expected_units
    assert normalization_uow.store.events
    assert normalization_uow.store.edges
    assert normalization_uow.store.observations
    assert len(normalization_uow.store.duplicate_groups) == 1
    assert first_output.duplicate_group_ids
    assert len(normalization_uow.store.output_versions) == record_count
    assert first_output.output_version == 1
    # All records are identical copies under one duplicate key: the first in
    # source order is the primary, every later copy is a replay pointing to it.
    first_page = normalization.read_normalized_page(
        NormalizationBatchReadRequestV1(
            organization_id="org-gold",
            consumer_module="L2-M05",
            batch_id=output.artifact_id,
            root_checksum=output.checksum_sha256,
        )
    ).outputs
    assert all(item.code != "DUPLICATE_REPLAY" for item in first_page[0].review_reasons)
    for later in first_page[1:]:
        replay = [item for item in later.review_reasons if item.code == "DUPLICATE_REPLAY"]
        assert len(replay) == 1
        assert replay[0].related_source_record_id == first_page[0].source_record_id
        assert later.completeness.value == "REVIEW_REQUIRED"
    for item in first_page:
        assert (item.completeness.value == "REVIEW_REQUIRED") == bool(item.review_reasons)
    replay_status = executor(command)
    assert replay_status.output_artifacts[0] == status.output_artifacts[0]
    assert len(normalization_uow.store.output_versions) == record_count
