from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ConfidenceBreakdownV1,
    EnrichmentValueV1,
    EvidenceBindingV1,
    ExactSemanticArtifactRefV1,
    ProcessorBasisV1,
    ProtectedPayloadRefV1,
    ReviewDispositionV1,
    SemanticArtifactReadResponseV1,
    SemanticBatchPageV1,
    SemanticBatchReadRequestV1,
    SemanticPolicyBindingV1,
    SemanticSubjectKind,
    SemanticSubjectRefV1,
    SemanticValueState,
)

SHA = "c" * 64


def _ref(owner: str, kind: str, object_id: str) -> ExactRefV1:
    return ExactRefV1(
        owner=owner,
        kind=kind,
        organization_id="org-1",
        object_id=object_id,
        version=1,
        schema_name=f"{owner.lower()}.{kind.lower()}",
        schema_version="1.0",
        checksum=SHA,
    )


def _artifact() -> EnrichmentValueV1:
    return EnrichmentValueV1(
        organization_id="org-1",
        artifact_id="artifact-1",
        logical_id="logical-1",
        version=1,
        subject=SemanticSubjectRefV1(
            kind=SemanticSubjectKind.RECORD,
            reference=_ref("L2-M04", "NORMALIZED_RECORD", "record-1"),
        ),
        semantic_key="customer.email",
        payload=ProtectedPayloadRefV1(
            payload_ref="encrypted://artifact-1",
            payload_checksum=SHA,
            encryption_key_ref="secret-ref:m06",
        ),
        processors=(
            ProcessorBasisV1(
                processor_kind="MODEL",
                processor_id="model-1",
                processor_version="1",
                processor_checksum=SHA,
            ),
        ),
        evidence=(
            EvidenceBindingV1(
                evidence=_ref("L2-M04", "EVIDENCE", "evidence-1"),
                support_role="PRIMARY",
            ),
        ),
        evidence_root=SHA,
        support_coverage_bp=10000,
        confidence=ConfidenceBreakdownV1(
            processor_bp=8000,
            evidence_bp=8000,
            source_bp=8000,
            consistency_bp=8000,
            raw_score_bp=8000,
            decision_score_bp=8000,
            calibration_state="CALIBRATED",
        ),
        disposition=ReviewDispositionV1(
            state="ACCEPTED",
            machine_score_bp=8000,
            applied_review_receipt=_ref("L2-M08", "REVIEW_RECEIPT", "review-1"),
        ),
        binding=SemanticPolicyBindingV1(policy_root=SHA, context_root=SHA, schema_root=SHA),
        artifact_checksum=SHA,
        created_at=datetime.now(UTC),
        value_state=SemanticValueState.VALID,
        datatype="EMAIL",
    )


def _artifact_ref(disposition: str = "ACCEPTED") -> ExactSemanticArtifactRefV1:
    return ExactSemanticArtifactRefV1(
        organization_id="org-1",
        artifact_id="artifact-1",
        logical_id="logical-1",
        version=1,
        artifact_kind="ENRICHMENT_VALUE",
        checksum=SHA,
        disposition=disposition,
        acceptance_basis="HUMAN_REVIEWED" if disposition == "ACCEPTED" else None,
    )


@pytest.mark.contract
def test_l3_reads_only_accepted_semantics_with_processor_review_and_protected_value_basis() -> None:
    request = SemanticBatchReadRequestV1(
        organization_id="org-1",
        consumer_module="L3-M01",
        batch_id="batch-1",
        batch_version=1,
        collection_root=SHA,
    )
    artifact = _artifact()
    response = SemanticArtifactReadResponseV1(reference=_artifact_ref(), artifact=artifact)
    page = SemanticBatchPageV1(
        organization_id="org-1",
        batch_id=request.batch_id,
        batch_version=1,
        page_number=1,
        view="ACCEPTED_ONLY",
        items=(_artifact_ref(),),
        page_root=SHA,
    )
    assert response.artifact.processors[0].processor_kind == "MODEL"
    assert response.artifact.payload is not None
    assert response.artifact.disposition.applied_review_receipt is not None
    assert page.items[0].acceptance_basis == "HUMAN_REVIEWED"


@pytest.mark.contract
def test_l3_all_view_and_rejected_items_fail_closed() -> None:
    with pytest.raises(ValidationError):
        SemanticBatchReadRequestV1(
            organization_id="org-1",
            consumer_module="L3-M01",
            batch_id="batch-1",
            batch_version=1,
            collection_root=SHA,
            view="ALL",
        )
    with pytest.raises(ValidationError):
        SemanticBatchPageV1(
            organization_id="org-1",
            batch_id="batch-1",
            batch_version=1,
            page_number=1,
            view="ACCEPTED_ONLY",
            items=(_artifact_ref("REJECTED"),),
            page_root=SHA,
        )
    with pytest.raises(ValidationError):
        SemanticArtifactReadResponseV1(
            reference=_artifact_ref().model_copy(update={"organization_id": "org-2"}),
            artifact=_artifact(),
        )
