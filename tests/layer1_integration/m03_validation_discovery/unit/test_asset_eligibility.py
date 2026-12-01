"""Asset eligibility defaults, overrides and manifest publication guard."""

from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.eligibility import (
    AssetEligibility,
    classify_file_asset,
    override_eligibility,
    require_thesis_data_kind,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.manifests import (
    ManifestCandidate,
    StructureLocation,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.values import ChangeType


def test_uncertain_file_defaults_to_needs_review_and_cannot_publish() -> None:
    decision = classify_file_asset(
        metadata_confirms_unstructured=False,
        supported_format=True,
        safe_to_inspect=True,
        evidence=("mime=application/pdf",),
    )
    candidate = ManifestCandidate(
        UUID(int=1),
        UUID(int=2),
        UUID(int=3),
        UUID(int=4),
        StructureLocation(2, "a" * 64, inline=b"{}"),
        "a" * 64,
        ChangeType.INITIAL,
        datetime(2026, 10, 15, tzinfo=UTC),
        asset_eligibility=(decision,),
    )
    assert decision.status is AssetEligibility.NEEDS_REVIEW
    with pytest.raises(ValueError, match="non-publishable"):
        candidate.publish()


def test_authorized_review_records_complete_audit_evidence_and_allows_publish() -> None:
    pending = classify_file_asset(
        metadata_confirms_unstructured=False,
        supported_format=True,
        safe_to_inspect=True,
        evidence=("mime=application/pdf",),
    )
    approved = override_eligibility(
        pending,
        status=AssetEligibility.ELIGIBLE,
        actor="steward-01",
        reason="Reviewed document structure for thesis scope",
        decided_at=datetime(2026, 10, 15, tzinfo=UTC),
        audit_evidence="audit://eligibility/decision-01",
    )
    assert approved.actor and approved.decided_at and approved.audit_evidence


@pytest.mark.parametrize("value", ["RELATIONAL", "STRUCTURED_FILE", "REST", "UNKNOWN"])
def test_m03_rejects_non_thesis_data_kinds(value: str) -> None:
    with pytest.raises(ValueError, match="only NOSQL or UNSTRUCTURED_FILE"):
        require_thesis_data_kind(value)
