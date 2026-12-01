from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.application import (
    ReadNormalizedPage,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    FieldState,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationInputBindingV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    OutputKind,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)


def test_local_m04_terminal_batch_is_readable_through_one_public_reader() -> None:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=1),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="a" * 64,
    )
    binding = NormalizationInputBindingV1(
        organization_id="org",
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        artifact=artifact,
        source={
            "source_id": UUID(int=2),
            "config_version_id": UUID(int=3),
            "manifest_id": UUID(int=4),
            "manifest_version": 1,
            "reference_id": UUID(int=5),
            "asset_id": "asset",
        },
        upstream_batch_checksum="a" * 64,
        input_binding_digest="b" * 64,
    )
    policy = PolicyBindingV1(
        normalization_policy_id="norm",
        normalization_policy_version="1",
        normalization_policy_checksum="c" * 64,
        mapping_policy_id="map",
        mapping_policy_version="1",
        mapping_policy_checksum="d" * 64,
        binding_digest="e" * 64,
    )
    evidence = RawEvidenceReferenceV1(
        upstream_artifact=artifact,
        source_identity="record",
        source_path="name",
        raw_value_checksum="f" * 64,
    )
    field = NormalizedFieldV1(
        field_id="1" * 64,
        canonical_path="customer.name",
        state=FieldState.VALID,
        value=NormalizedValueV1(kind=ValueKind.TEXT, value="Alice"),
        evidence=(evidence,),
        mapping_rule_id="name",
        transformation_reason="UNICODE_NFC",
        field_checksum="2" * 64,
    )
    output = NormalizedRecordV1(
        organization_id="org",
        run_id=UUID(int=6),
        step_run_id=UUID(int=7),
        output_id="3" * 64,
        output_version=1,
        input_binding=binding,
        policy_binding=policy,
        completeness=Completeness.COMPLETE,
        fields=(field,),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 10, 28, tzinfo=UTC),
        output_checksum="6" * 64,
        source_record_id="7" * 64,
    )
    batch_id = UUID(int=8)
    root = "8" * 64
    reference = NormalizationBatchReferenceV1(
        organization_id="org",
        batch_id=batch_id,
        output_kind=OutputKind.NORMALIZED_RECORD,
        output_count=1,
        root_checksum=root,
        terminal_checkpoint_id=UUID(int=9),
    )
    page = NormalizationBatchPageV1(
        organization_id="org",
        batch_id=batch_id,
        root_checksum=root,
        outputs=(output,),
        page_checksum="9" * 64,
    )
    factory = InMemoryUnitOfWorkFactory()
    factory.store.batches[("org", batch_id)] = reference
    factory.store.put_page(page)
    request = NormalizationBatchReadRequestV1(
        organization_id="org",
        consumer_module="L2-M06",
        batch_id=batch_id,
        root_checksum=root,
    )
    assert ReadNormalizedPage(factory)(request).outputs == (output,)
