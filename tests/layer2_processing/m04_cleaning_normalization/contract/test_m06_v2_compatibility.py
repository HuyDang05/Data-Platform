from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1.reader import (
    NormalizationBatchReferenceV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    DocumentEvidenceLocatorV1,
    EvidenceReadRequestV1,
    EvidenceSliceV1,
    EvidenceSupportRole,
    NormalizationBatchReferenceV2,
    OutputKindCountV2,
)

SHA = "b" * 64


def _ref(owner: str = "L2-M04") -> ExactRefV1:
    return ExactRefV1(
        owner=owner,
        kind="NORMALIZED_OUTPUT",
        organization_id="org-1",
        object_id="output-1",
        version=1,
        schema_name="normalization.output",
        schema_version="2.0",
        checksum=SHA,
    )


@pytest.mark.contract
def test_exact_batch_counts_and_checkpoint_are_bound() -> None:
    value = NormalizationBatchReferenceV2(
        organization_id="org-1",
        batch_id=uuid4(),
        batch_version=1,
        output_count=2,
        counts=(OutputKindCountV2(output_kind="NORMALIZED_RECORD", count=2),),
        root_checksum=SHA,
        terminal_checkpoint=ExactRefV1(
            owner="L2-M04",
            kind="CHECKPOINT",
            organization_id="org-1",
            object_id="cp-1",
            version=1,
            schema_name="normalization.checkpoint",
            schema_version="2.0",
            checksum=SHA,
        ),
    )
    assert value.state == "SEALED"


@pytest.mark.contract
def test_evidence_offsets_and_batch_limit_fail_closed() -> None:
    with pytest.raises(ValidationError):
        DocumentEvidenceLocatorV1(source_element_id="element-1", codepoint_start=5, codepoint_end=5)
    evidence = EvidenceSliceV1(
        organization_id="org-1",
        evidence_id="evidence-1",
        source_reference=_ref(),
        support_role=EvidenceSupportRole.PRIMARY,
        locator=DocumentEvidenceLocatorV1(source_element_id="element-1"),
        slice_checksum=SHA,
    )
    assert evidence.locator.locator_kind == "DOCUMENT"
    with pytest.raises(ValidationError):
        EvidenceReadRequestV1(
            organization_id="org-1",
            consumer_module="L2-M06",
            evidence_refs=tuple(_ref() for _ in range(101)),
        )


@pytest.mark.contract
def test_v1_normalization_reference_remains_v1() -> None:
    assert NormalizationBatchReferenceV1.model_fields["schema_version"].default == "1.0"
    assert "batch_version" not in NormalizationBatchReferenceV1.model_fields
