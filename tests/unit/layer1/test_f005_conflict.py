"""Conflicts: verified Finance vs HR, asset vs field sensitivity, two documents, safety."""

from __future__ import annotations

from data_platform.layer1.domain.conflict import (
    apply_conflict_severity,
    detect_conflicts,
    verified_values_unchanged,
)


def _claim(
    claim_id: str,
    *,
    claim_type: str = "DOMAIN",
    value: str,
    term_id: str | None = None,
    target_level: str = "ASSET",
    field: str | None = None,
    method: str = "LLM",
) -> dict[str, object]:
    return {
        "claim_id": claim_id,
        "claim_type": claim_type,
        "proposed_value": value,
        "term_id": term_id,
        "target_level": target_level,
        "target_field_path": field,
        "method": method,
        "verification_status": "PROPOSED",
        "conflict_severity": "NONE",
    }


def test_verified_finance_versus_hr_proposal_is_high_and_immutable() -> None:
    verified = (
        {
            "annotation_id": "ann-finance",
            "claim_type": "DOMAIN",
            "proposed_value": "Finance",
            "term_id": "term.domain.finance",
            "target_level": "ASSET",
            "target_field_path": None,
        },
    )
    claims = [_claim("c-hr", value="HR", term_id="term.domain.hr")]
    reports = detect_conflicts(claims, verified=verified)
    assert reports and reports[0].severity == "HIGH"
    assert reports[0].reason == "VERIFIED_VS_PROPOSAL"
    assert reports[0].suggested_route == "PENDING_REVIEW"
    apply_conflict_severity(claims, reports)
    assert claims[0]["conflict_severity"] == "HIGH"
    assert verified_values_unchanged(verified, claims)
    assert verified[0]["proposed_value"] == "Finance"


def test_asset_versus_field_sensitivity_conflict() -> None:
    claims = [
        _claim("c-asset", claim_type="SENSITIVITY", value="INTERNAL", method="RULE"),
        _claim(
            "c-field",
            claim_type="SENSITIVITY",
            value="RESTRICTED",
            target_level="FIELD",
            field="email",
            method="RULE",
        ),
    ]
    reports = detect_conflicts(claims)
    assert any(item.reason == "ASSET_VS_FIELD_SENSITIVITY" for item in reports)
    assert all(item.severity in {"MEDIUM", "HIGH"} for item in reports)


def test_two_document_domain_claims_conflict() -> None:
    claims = [
        _claim("c-hr", value="HR", method="DOCUMENT_CONTEXT"),
        _claim("c-cust", value="Customer", method="DOCUMENT_CONTEXT"),
    ]
    reports = detect_conflicts(claims)
    assert any(item.reason == "DOCUMENT_VS_DOCUMENT" for item in reports)


def test_safety_beats_llm_public() -> None:
    claims = [_claim("c-pub", claim_type="SENSITIVITY", value="PUBLIC", method="LLM")]
    reports = detect_conflicts(claims, blocked=True)
    assert reports[0].reason == "SAFETY_BEATS_LLM"
    assert reports[0].severity == "HIGH"
    assert reports[0].suggested_route == "BLOCKED"
