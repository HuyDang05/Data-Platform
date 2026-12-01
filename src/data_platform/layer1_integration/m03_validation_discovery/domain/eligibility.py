"""Asset eligibility decisions for the two thesis data kinds."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class AssetEligibility(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class AcceptedDataKind(StrEnum):
    NOSQL = "NOSQL"
    UNSTRUCTURED_FILE = "UNSTRUCTURED_FILE"


def require_thesis_data_kind(value: str) -> AcceptedDataKind:
    try:
        return AcceptedDataKind(value)
    except ValueError as error:
        raise ValueError("M03 accepts only NOSQL or UNSTRUCTURED_FILE") from error


@dataclass(frozen=True, slots=True)
class EligibilityDecision:
    status: AssetEligibility
    reason: str
    evidence: tuple[str, ...]
    actor: str | None = None
    decided_at: datetime | None = None
    audit_evidence: str | None = None

    def __post_init__(self) -> None:
        if not self.reason.strip() or not self.evidence:
            raise ValueError("eligibility requires reason and evidence")
        override_fields = (self.actor, self.decided_at, self.audit_evidence)
        if any(value is not None for value in override_fields) and not all(
            value is not None for value in override_fields
        ):
            raise ValueError("human decisions require actor, timestamp and audit evidence")


def classify_file_asset(
    *,
    metadata_confirms_unstructured: bool,
    supported_format: bool,
    safe_to_inspect: bool,
    evidence: tuple[str, ...],
) -> EligibilityDecision:
    if not supported_format:
        return EligibilityDecision(
            AssetEligibility.OUT_OF_SCOPE, "file format is not supported", evidence
        )
    if not safe_to_inspect:
        return EligibilityDecision(
            AssetEligibility.OUT_OF_SCOPE, "asset cannot be inspected safely", evidence
        )
    if metadata_confirms_unstructured:
        return EligibilityDecision(
            AssetEligibility.ELIGIBLE, "metadata evidence confirms thesis data kind", evidence
        )
    return EligibilityDecision(
        AssetEligibility.NEEDS_REVIEW,
        "metadata cannot establish file structure with sufficient confidence",
        evidence,
    )


def override_eligibility(
    decision: EligibilityDecision,
    *,
    status: AssetEligibility,
    actor: str,
    reason: str,
    decided_at: datetime,
    audit_evidence: str,
) -> EligibilityDecision:
    if decision.status is not AssetEligibility.NEEDS_REVIEW:
        raise ValueError("only NEEDS_REVIEW assets may be overridden")
    if status is AssetEligibility.NEEDS_REVIEW:
        raise ValueError("override must resolve the review")
    return EligibilityDecision(
        status,
        reason,
        decision.evidence,
        actor=actor,
        decided_at=decided_at,
        audit_evidence=audit_evidence,
    )


def require_publishable(decisions: tuple[EligibilityDecision, ...]) -> None:
    blocked = [
        decision.status.value
        for decision in decisions
        if decision.status is not AssetEligibility.ELIGIBLE
    ]
    if blocked:
        raise ValueError(f"manifest contains non-publishable assets: {','.join(blocked)}")
