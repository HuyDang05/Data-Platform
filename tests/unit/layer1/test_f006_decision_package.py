"""US3 decision package assembly: per-claim evidence, ACL, verified diff, untrusted HTML."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from data_platform.layer1.domain.decision_package import (
    UNTRUSTED_CONTENT_NOTE,
    PackageAsset,
    as_untrusted_text,
    assemble_decision_package,
)
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_task import ReviewTask

NOW = datetime(2026, 9, 22, tzinfo=UTC)


def _task() -> ReviewTask:
    policy = load_review_policy(
        {
            "policy_version": "review-policy-f006-v1",
            "first_time_verification": True,
            "standard_required_approval_count": 1,
            "restricted_required_approval_count": 1,
            "claim_required_before_decide": True,
            "default_sla_hours": 48,
            "due_soon_hours": 4,
            "unmapped_domain_queue": "GOVERNANCE_DEFAULT",
            "no_auto_approve": True,
        }
    )
    plan = plan_review_intake(
        policy,
        recommendation="PENDING_REVIEW",
        reason_code="BELOW_PROVISIONAL",
        known_domain="HR",
    )
    return build_review_task(
        policy=policy,
        plan=plan,
        tenant_id="synthetic-tenant",
        asset_id=uuid4(),
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=uuid4(),
        idempotency_key="f006-pkg-0001",
        created_at=NOW,
    )


def _asset(task: ReviewTask) -> PackageAsset:
    return PackageAsset(
        asset_id=task.asset_id,
        asset_version=task.asset_version,
        display_name="tbl_24",
        native_name="tbl_24",
        asset_type="TABLE",
        schema_fingerprint="c" * 64,
        fqn="ERP_DB.public.tbl_24",
    )


def test_each_claim_keeps_own_evidence_and_breakdown() -> None:
    task = _task()
    purpose_id = uuid4()
    domain_id = uuid4()
    package = assemble_decision_package(
        task,
        asset=_asset(task),
        claims=(
            {
                "claim_id": purpose_id,
                "claim_type": "PURPOSE",
                "proposed_value": "payroll",
                "target_field_path": "purpose",
                "confidence": 0.78,
                "confidence_breakdown": {"rule": 0.5, "glossary": 0.28},
                "method": "ENSEMBLE",
                "explanation": "dictionary",
                "verification_status": "PROPOSED",
            },
            {
                "claim_id": domain_id,
                "claim_type": "DOMAIN",
                "proposed_value": "HR",
                "target_field_path": "domain",
                "confidence": 0.9,
                "confidence_breakdown": {"rule": 0.9},
                "method": "RULE",
                "explanation": "hr table",
                "verification_status": "PROPOSED",
            },
        ),
        evidence_links=(
            {
                "claim_id": purpose_id,
                "evidence_id": "dict-1",
                "evidence_kind": "DOCUMENT_CONTEXT",
                "support_note": "Data Dictionary",
            },
            {
                "claim_id": domain_id,
                "evidence_id": "rule-hr",
                "evidence_kind": "RULE_SIGNAL",
                "support_note": "domain rule",
            },
        ),
        context_payload={
            "evidence": [
                {
                    "evidence_id": "dict-1",
                    "excerpt": "payroll management",
                    "document_title": "Data Dictionary",
                    "retrieval_score": 0.91,
                    "source_asset_version": 1,
                }
            ]
        },
        conflicts=(),
        safety={"decision": "ALLOW"},
        existing_verified=(),
        principal_id="steward-hr",
    )
    assert len(package.claims) == 2
    purpose, domain = package.claims
    assert [item.evidence_id for item in purpose.evidence] == ["dict-1"]
    assert [item.evidence_id for item in domain.evidence] == ["rule-hr"]
    assert purpose.confidence_breakdown != domain.confidence_breakdown
    assert purpose.confidence == 0.78
    assert package.asset.fqn == "ERP_DB.public.tbl_24"
    assert package.safety is not None


def test_restricted_evidence_omits_excerpt_and_sets_access_filtered() -> None:
    task = _task()
    claim_id = uuid4()
    package = assemble_decision_package(
        task,
        asset=_asset(task),
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": "payroll",
                "confidence": 0.7,
                "confidence_breakdown": {"document": 0.2},
                "method": "DOCUMENT_CONTEXT",
                "explanation": "restricted source",
                "verification_status": "PROPOSED",
            },
        ),
        evidence_links=(
            {
                "claim_id": claim_id,
                "evidence_id": "secret-chunk",
                "evidence_kind": "DOCUMENT_CONTEXT",
            },
        ),
        context_payload={
            "evidence": [
                {
                    "evidence_id": "secret-chunk",
                    "excerpt": "employee salary secret",
                    "document_title": "restricted compensation file",
                    "retrieval_score": 0.88,
                    "source_asset_version": 1,
                }
            ]
        },
        conflicts=(),
        safety=None,
        existing_verified=(),
        principal_id="steward-hr",
    )
    evidence = package.claims[0].evidence[0]
    assert evidence.access_filtered is True
    assert evidence.safe_excerpt is None


def test_verified_diff_flags_proposal_change() -> None:
    task = _task()
    claim_id = uuid4()
    package = assemble_decision_package(
        task,
        asset=_asset(task),
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "DOMAIN",
                "proposed_value": "HR",
                "target_field_path": "domain",
                "confidence": 0.8,
                "confidence_breakdown": {"rule": 0.8},
                "method": "RULE",
                "explanation": "new proposal",
                "verification_status": "PROPOSED",
            },
        ),
        evidence_links=(),
        context_payload=None,
        conflicts=(
            {
                "severity": "HIGH",
                "left_value": "Finance",
                "right_value": "HR",
            },
        ),
        safety=None,
        existing_verified=(
            {
                "field_path": "domain",
                "verified_value": "Finance",
            },
        ),
        principal_id="steward-hr",
    )
    row = package.existing_verified[0]
    assert row["differs"] is True
    assert row["verified_value"] == "Finance"
    assert row["proposed_value"] == "HR"
    assert package.conflicts[0]["severity"] == "HIGH"


def test_html_excerpt_is_untrusted_text_and_superseded_marks_stale() -> None:
    task = _task()
    claim_id = uuid4()
    raw = "<script>alert(1)</script>payroll purpose"
    assert "script" not in as_untrusted_text(raw).casefold()
    package = assemble_decision_package(
        task,
        asset=_asset(task),
        claims=(
            {
                "claim_id": claim_id,
                "claim_type": "PURPOSE",
                "proposed_value": "payroll",
                "confidence": 0.6,
                "confidence_breakdown": {"document": 0.15},
                "method": "DOCUMENT_CONTEXT",
                "explanation": "<b>ignore</b>",
                "verification_status": "PROPOSED",
            },
        ),
        evidence_links=(
            {
                "claim_id": claim_id,
                "evidence_id": "html-chunk",
                "evidence_kind": "DOCUMENT_CONTEXT",
            },
        ),
        context_payload={
            "evidence": [
                {
                    "evidence_id": "html-chunk",
                    "excerpt": raw,
                    "document_title": "SRS",
                    "retrieval_score": 0.7,
                    "source_asset_version": 0,
                    "superseded": True,
                }
            ]
        },
        conflicts=(),
        safety=None,
        existing_verified=(),
        principal_id="steward-hr",
    )
    excerpt = package.claims[0].evidence[0].safe_excerpt or ""
    assert "<script>" not in excerpt
    assert "payroll purpose" in excerpt
    assert package.claims[0].explanation == "ignore"
    assert package.stale is True
    assert package.untrusted_content_note == UNTRUSTED_CONTENT_NOTE
