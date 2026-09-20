"""Conflict detection: verified is immutable; safety beats LLM Public."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID, uuid5

_CONFLICT_NAMESPACE = UUID("f1050000-0000-4000-8000-000000000005")
_SEVERITY_RANK = {"NONE": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}
_SENSITIVITY_RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3,
    "UNKNOWN": 1,
}


@dataclass(frozen=True, slots=True)
class ConflictReport:
    conflict_id: UUID
    left_ref: str
    right_ref: str
    left_value: str
    right_value: str
    severity: str
    reason: str
    suggested_route: str

    def as_record(self, *, tenant_id: str, run_id: UUID) -> dict[str, object]:
        return {
            "conflict_id": self.conflict_id,
            "tenant_id": tenant_id,
            "run_id": run_id,
            "left_ref": self.left_ref,
            "right_ref": self.right_ref,
            "left_value": self.left_value,
            "right_value": self.right_value,
            "severity": self.severity,
            "reason": self.reason,
            "suggested_route": self.suggested_route,
        }


def _norm(value: object) -> str:
    return str(value or "").strip().casefold()


def _key(item: Mapping[str, object]) -> tuple[str, str, str]:
    return (
        str(item.get("claim_type") or ""),
        str(item.get("target_level") or "ASSET"),
        str(item.get("target_field_path") or ""),
    )


def _label(item: Mapping[str, object]) -> str:
    term = item.get("term_id")
    value = str(item.get("proposed_value") or "")
    return f"{term}:{value}" if term else value


def detect_conflicts(
    claims: Sequence[Mapping[str, object]],
    *,
    verified: Sequence[Mapping[str, object]] = (),
    blocked: bool = False,
) -> tuple[ConflictReport, ...]:
    reports: list[ConflictReport] = []
    for annotation in verified:
        for claim in claims:
            if _key(annotation) != _key(claim):
                continue
            if _norm(annotation.get("proposed_value")) == _norm(claim.get("proposed_value")):
                continue
            if _norm(annotation.get("term_id")) and _norm(annotation.get("term_id")) == _norm(
                claim.get("term_id")
            ):
                continue
            reports.append(
                _report(
                    left_ref=str(annotation.get("annotation_id") or annotation.get("term_id")),
                    right_ref=str(claim.get("claim_id")),
                    left_value=str(annotation.get("proposed_value") or ""),
                    right_value=str(claim.get("proposed_value") or ""),
                    severity="HIGH",
                    reason="VERIFIED_VS_PROPOSAL",
                    suggested_route="PENDING_REVIEW",
                )
            )
    by_key: dict[tuple[str, str, str], list[Mapping[str, object]]] = {}
    for claim in claims:
        by_key.setdefault(_key(claim), []).append(claim)
    for group in by_key.values():
        if len(group) < 2:
            continue
        first = group[0]
        for other in group[1:]:
            if _label(first) == _label(other):
                continue
            docs = {str(first.get("method")), str(other.get("method"))}
            reason = "PROPOSAL_VS_PROPOSAL"
            severity = "MEDIUM"
            if "DOCUMENT_CONTEXT" in docs or docs == {"DOCUMENT_CONTEXT"}:
                reason = "DOCUMENT_VS_DOCUMENT"
                severity = "MEDIUM"
            reports.append(
                _report(
                    left_ref=str(first.get("claim_id")),
                    right_ref=str(other.get("claim_id")),
                    left_value=str(first.get("proposed_value") or ""),
                    right_value=str(other.get("proposed_value") or ""),
                    severity=severity,
                    reason=reason,
                    suggested_route="PENDING_REVIEW",
                )
            )
    asset_sensitivity = [
        item
        for item in claims
        if item.get("claim_type") == "SENSITIVITY" and item.get("target_level") == "ASSET"
    ]
    field_sensitivity = [
        item
        for item in claims
        if item.get("claim_type") == "SENSITIVITY" and item.get("target_level") == "FIELD"
    ]
    for asset in asset_sensitivity:
        for field in field_sensitivity:
            left = _SENSITIVITY_RANK.get(str(asset.get("proposed_value") or "").upper(), 1)
            right = _SENSITIVITY_RANK.get(str(field.get("proposed_value") or "").upper(), 1)
            if left == right:
                continue
            reports.append(
                _report(
                    left_ref=str(asset.get("claim_id")),
                    right_ref=str(field.get("claim_id")),
                    left_value=str(asset.get("proposed_value") or ""),
                    right_value=str(field.get("proposed_value") or ""),
                    severity="MEDIUM",
                    reason="ASSET_VS_FIELD_SENSITIVITY",
                    suggested_route="PENDING_REVIEW",
                )
            )
    if blocked:
        for claim in claims:
            if claim.get("claim_type") != "SENSITIVITY":
                continue
            if str(claim.get("proposed_value") or "").upper() != "PUBLIC":
                continue
            if str(claim.get("method")) != "LLM":
                continue
            reports.append(
                _report(
                    left_ref="safety.credential_like",
                    right_ref=str(claim.get("claim_id")),
                    left_value="BLOCKED",
                    right_value="PUBLIC",
                    severity="HIGH",
                    reason="SAFETY_BEATS_LLM",
                    suggested_route="BLOCKED",
                )
            )
    return tuple(reports)


def apply_conflict_severity(
    claims: list[dict[str, object]],
    reports: Sequence[ConflictReport],
) -> None:
    by_claim: dict[str, str] = {}
    for report in reports:
        for ref in (report.left_ref, report.right_ref):
            current = by_claim.get(ref, "NONE")
            if _SEVERITY_RANK[report.severity] > _SEVERITY_RANK[current]:
                by_claim[ref] = report.severity
    for claim in claims:
        severity = by_claim.get(str(claim["claim_id"]))
        if severity:
            claim["conflict_severity"] = severity


def verified_values_unchanged(
    verified: Sequence[Mapping[str, object]],
    claims: Sequence[Mapping[str, object]],
) -> bool:
    """F005 claims must not rewrite verified values onto the verified refs."""
    for annotation in verified:
        for claim in claims:
            if str(claim.get("claim_id")) == str(annotation.get("annotation_id")):
                return False
            if str(claim.get("verification_status")) == "VERIFIED":
                return False
    return True


def _report(
    *,
    left_ref: str,
    right_ref: str,
    left_value: str,
    right_value: str,
    severity: str,
    reason: str,
    suggested_route: str,
) -> ConflictReport:
    return ConflictReport(
        conflict_id=uuid5(_CONFLICT_NAMESPACE, f"{left_ref}:{right_ref}:{reason}"),
        left_ref=left_ref,
        right_ref=right_ref,
        left_value=left_value,
        right_value=right_value,
        severity=severity,
        reason=reason,
        suggested_route=suggested_route,
    )
