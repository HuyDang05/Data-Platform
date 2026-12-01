from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    AvailableSourceValueV1,
    EvidenceReadRequestV1,
    ProviderSourceMetadataV1,
    SourceFieldAvailabilityV1,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2.reader import (
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.batches import (
    SemanticBatchReadRequestV1,
)
from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    MaterializationAuthorizationV2,
    MaterializationVerificationRequestV2,
)

H = "a" * 64


def _ref() -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="EVIDENCE",
        organization_id="org-a",
        object_id="evidence-1",
        version=1,
        schema_name="evidence.v1",
        schema_version="1.0",
        checksum=H,
    )


@pytest.mark.contract
def test_m04_can_read_exact_owner_metadata_but_not_m07_payloads() -> None:
    assert (
        EvidenceReadRequestV1(
            organization_id="org-a", consumer_module="L3-M04", evidence_refs=(_ref(),)
        ).consumer_module
        == "L3-M04"
    )
    assert (
        EntityResolutionBatchReadRequestV2(
            organization_id="org-a",
            consumer_module="L3-M04",
            batch_id=uuid4(),
            batch_version=1,
            root_checksum=H,
        ).consumer_module
        == "L3-M04"
    )
    assert (
        SemanticBatchReadRequestV1(
            organization_id="org-a",
            consumer_module="L3-M04",
            batch_id="semantic-1",
            batch_version=1,
            collection_root=H,
        ).view
        == "ACCEPTED_ONLY"
    )
    verification = MaterializationVerificationRequestV2(
        organization_id="org-a",
        artifact_id="chunk-set-1",
        artifact_version=1,
        expected_artifact_checksum=H,
    )
    assert "payload" not in verification.model_dump()
    with pytest.raises(ValidationError):
        MaterializationAuthorizationV2(
            consumer_module="L3-M04",
            principal_id="m04",
            organization_id="org-a",
            purpose="MATERIALIZE_PUBLISHED_VECTOR_INDEX",
            policy_revision="1",
        )


@pytest.mark.contract
def test_provider_absence_is_explicit_and_provider_specific() -> None:
    missing = AvailableSourceValueV1(availability="NOT_PROVIDED")
    drive = ProviderSourceMetadataV1(
        provider="GOOGLE_DRIVE",
        source_asset_id="asset-1",
        file_id=AvailableSourceValueV1(availability="PRESENT", value="file-1"),
        revision_id=missing,
        modified_time=missing,
        provider_checksum=missing,
        collection=AvailableSourceValueV1(availability="NOT_APPLICABLE"),
        document_id=AvailableSourceValueV1(availability="NOT_APPLICABLE"),
    )
    assert drive.revision_id.availability == SourceFieldAvailabilityV1.NOT_PROVIDED
    with pytest.raises(ValidationError):
        ProviderSourceMetadataV1(
            provider="MONGODB",
            source_asset_id="asset-2",
            file_id=AvailableSourceValueV1(availability="PRESENT", value="invented"),
            revision_id=missing,
            modified_time=missing,
            provider_checksum=missing,
            collection=AvailableSourceValueV1(availability="PRESENT", value="records"),
            document_id=AvailableSourceValueV1(availability="PRESENT", value="abc"),
        )
