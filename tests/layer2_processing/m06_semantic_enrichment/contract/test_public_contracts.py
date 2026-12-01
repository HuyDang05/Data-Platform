from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ConfidenceBreakdownV1,
    EnrichmentValueV1,
    EvidenceBindingV1,
    ProtectedPayloadRefV1,
    ReviewDispositionV1,
    SemanticPolicyBindingV1,
    SemanticSubjectKind,
    SemanticSubjectRefV1,
    SemanticValueState,
)

SHA = "e" * 64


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


def _confidence() -> ConfidenceBreakdownV1:
    return ConfidenceBreakdownV1(
        processor_bp=10000,
        evidence_bp=10000,
        source_bp=10000,
        consistency_bp=10000,
        raw_score_bp=10000,
        decision_score_bp=10000,
        calibration_state="CALIBRATED",
    )


@pytest.mark.contract
def test_semantic_contracts_are_strict_and_frozen() -> None:
    value = EnrichmentValueV1(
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
        evidence=(
            EvidenceBindingV1(
                evidence=_ref("L2-M04", "EVIDENCE", "evidence-1"),
                support_role="PRIMARY",
            ),
        ),
        evidence_root=SHA,
        support_coverage_bp=10000,
        confidence=_confidence(),
        disposition=ReviewDispositionV1(state="ACCEPTED", machine_score_bp=10000),
        binding=SemanticPolicyBindingV1(policy_root=SHA, context_root=SHA, schema_root=SHA),
        artifact_checksum=SHA,
        created_at=datetime.now(UTC),
        value_state=SemanticValueState.VALID,
        datatype="EMAIL",
    )
    with pytest.raises(ValidationError):
        EnrichmentValueV1.model_validate({**value.model_dump(), "unknown": True})
    with pytest.raises(ValidationError):
        EnrichmentValueV1.model_validate({**value.model_dump(), "schema_version": "2.0"})
    with pytest.raises(ValidationError):
        EnrichmentValueV1.model_validate({**value.model_dump(), "value_state": "MISSING"})


@pytest.mark.contract
def test_uncalibrated_confidence_is_capped() -> None:
    with pytest.raises(ValidationError):
        ConfidenceBreakdownV1(
            processor_bp=10000,
            evidence_bp=10000,
            source_bp=10000,
            consistency_bp=10000,
            raw_score_bp=10000,
            decision_score_bp=9800,
            calibration_state="UNCALIBRATED",
        )
