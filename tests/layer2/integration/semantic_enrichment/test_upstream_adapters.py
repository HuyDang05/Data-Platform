import pytest

from data_platform.layer2.cleaning_normalization.application.queries.resolve_evidence_v2 import (
    ResolveEvidenceV2,
)
from data_platform.layer2.cleaning_normalization.infrastructure.evidence_reader import (
    InMemoryDurableEvidenceStore,
)
from data_platform.layer2.cleaning_normalization.public.v2 import (
    EvidenceReadRequestV1,
    EvidenceSliceV1,
)
from data_platform.layer2.processing_workflow.public.v2 import ExactRefV1


def _reference(organization_id: str = "tenant-a") -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind="NORMALIZED_FIELD",
        organization_id=organization_id,
        object_id="field-1",
        version=1,
        schema_name="normalized-field",
        schema_version="2.0",
        checksum="a" * 64,
    )


def test_durable_evidence_requires_exact_tenant_grant_and_checksum() -> None:
    store = InMemoryDurableEvidenceStore()
    reference = _reference()
    slice_value = EvidenceSliceV1(
        organization_id="tenant-a",
        evidence_id="evidence-1",
        source_reference=reference,
        support_role="PRIMARY",
        locator={"locator_kind": "RECORD", "source_path": "/email"},
        slice_checksum="a" * 64,
    )
    store.put(slice_value, object_id="field-1", version=1)
    request = EvidenceReadRequestV1(
        organization_id="tenant-a", consumer_module="L2-M06", evidence_refs=(reference,)
    )
    with pytest.raises(PermissionError):
        ResolveEvidenceV2(store)(request)
    store.grant("tenant-a", "L2-M06", "field-1")
    assert ResolveEvidenceV2(store)(request).slices == (slice_value,)
