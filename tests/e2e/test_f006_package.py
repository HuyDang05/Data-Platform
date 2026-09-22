"""E2E US3 AC-014-AC-019 Fixture A/B/C decision packages."""

from __future__ import annotations

from uuid import UUID, uuid4

from data_platform.layer1.application.use_cases.get_decision_package import GetDecisionPackage
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
from data_platform.layer1.domain.decision_package import UNTRUSTED_CONTENT_NOTE
from data_platform.layer1.domain.review_policy import (
    build_review_task,
    load_review_policy,
    plan_review_intake,
)
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
from data_platform.shared.contracts.access import AccessContext
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _Repo,
    _Source,
    _version,
)
from integration.layer1.test_f006_ingest import _ReviewUnit

CORRELATION = UUID("33333333-3333-4333-8333-333333333333")


def _context(actor: str) -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id=actor,
        correlation_id=CORRELATION,
    )


def _unit() -> _ReviewUnit:
    asset_id = uuid4()
    return _ReviewUnit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("purpose", "email", "full_name", "phone"))},
        _Source(SOURCE_ID),
    )


def _seed_task(
    unit: _ReviewUnit, *, domain: str, key: str, run_id: UUID | None = None
) -> ReviewTask:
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
        known_domain=domain,
    )
    asset_id = next(iter(unit.assets))
    task = build_review_task(
        policy=policy,
        plan=plan,
        tenant_id=TENANT,
        asset_id=asset_id,
        asset_version=1,
        proposal_id=uuid4(),
        classification_run_id=run_id or uuid4(),
        input_fingerprint="a" * 64,
        evidence_fingerprint="b" * 64,
        reason_codes=("BELOW_PROVISIONAL",),
        correlation_id=CORRELATION,
        idempotency_key=key,
        created_at=NOW,
    )
    unit.insert_review_task(task)
    return task


def _attach_context(unit: _ReviewUnit, run_id: UUID, payload: dict[str, object]) -> None:
    package_id = uuid4()
    run = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=next(iter(unit.assets)),
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key=f"f006-pkg-{run_id.hex[:12]}",
        versions=default_component_versions(context_package_id=package_id),
        now=NOW,
        run_id=run_id,
        schema_fingerprint="e" * 64,
    )
    unit.classifications[run_id] = run
    unit.packages[package_id] = payload


def test_ac014_fixture_a_package_has_asset_claims_evidence_safety() -> None:
    unit = _unit()
    purpose_id = uuid4()
    task = _seed_task(unit, domain="HR", key="f006-e2e-a-0001")
    unit.claims.append(
        {
            "claim_id": purpose_id,
            "claim_type": "PURPOSE",
            "proposed_value": "Quan ly luong",
            "target_field_path": "purpose",
            "term_id": None,
            "confidence": 0.78,
            "confidence_breakdown": {"rule": 0.4, "glossary": 0.23, "document": 0.15},
            "method": "ENSEMBLE",
            "explanation": "Data Dictionary",
            "verification_status": "PROPOSED",
            "routing_reason": "BELOW_PROVISIONAL",
        }
    )
    unit.evidence.append(
        {
            "claim_id": purpose_id,
            "evidence_id": "dict-24",
            "evidence_kind": "DOCUMENT_CONTEXT",
            "support_note": "Data Dictionary tbl_24",
        }
    )
    unit.safety = {"decision": "ALLOW", "reason_code": "SAFE"}
    _attach_context(
        unit,
        task.classification_run_id,
        {
            "evidence": [
                {
                    "evidence_id": "dict-24",
                    "excerpt": "payroll dictionary for tbl_24",
                    "document_title": "Data Dictionary",
                    "retrieval_score": 0.86,
                    "source_asset_version": 1,
                }
            ]
        },
    )
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task.id, context=_context("steward-hr")
    )
    assert package.asset.asset_version == 1
    assert package.asset.native_name == "customers"
    assert len(package.claims) == 1
    claim = package.claims[0]
    assert claim.confidence == 0.78
    assert "rule" in claim.confidence_breakdown
    assert claim.evidence[0].safe_excerpt is not None
    assert package.safety is not None
    assert package.untrusted_content_note == UNTRUSTED_CONTENT_NOTE


def test_ac015_fixture_b_each_pii_claim_has_own_evidence() -> None:
    unit = _unit()
    name_id, email_id, phone_id = uuid4(), uuid4(), uuid4()
    task = _seed_task(unit, domain="Customer", key="f006-e2e-b-0001")
    unit.claims.extend(
        [
            {
                "claim_id": name_id,
                "claim_type": "PII",
                "proposed_value": "PERSONAL_NAME",
                "target_field_path": "full_name",
                "confidence": 0.92,
                "confidence_breakdown": {"rule": 0.92},
                "method": "RULE",
                "explanation": "name field",
                "verification_status": "PROPOSED",
            },
            {
                "claim_id": email_id,
                "claim_type": "PII",
                "proposed_value": "EMAIL",
                "target_field_path": "email",
                "confidence": 0.95,
                "confidence_breakdown": {"rule": 0.95},
                "method": "RULE",
                "explanation": "email field",
                "verification_status": "PROPOSED",
            },
            {
                "claim_id": phone_id,
                "claim_type": "PII",
                "proposed_value": "PHONE",
                "target_field_path": "phone",
                "confidence": 0.88,
                "confidence_breakdown": {"rule": 0.88},
                "method": "RULE",
                "explanation": "phone field",
                "verification_status": "PROPOSED",
            },
        ]
    )
    unit.evidence.extend(
        [
            {
                "claim_id": name_id,
                "evidence_id": "rule-name",
                "evidence_kind": "RULE_SIGNAL",
                "support_note": "full_name",
            },
            {
                "claim_id": email_id,
                "evidence_id": "rule-email",
                "evidence_kind": "RULE_SIGNAL",
                "support_note": "email",
            },
            {
                "claim_id": phone_id,
                "evidence_id": "rule-phone",
                "evidence_kind": "RULE_SIGNAL",
                "support_note": "phone",
            },
        ]
    )
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task.id, context=_context("steward-crm")
    )
    by_field = {claim.proposed_value: claim for claim in package.claims}
    assert set(by_field) == {"PERSONAL_NAME", "EMAIL", "PHONE"}
    assert [item.evidence_id for item in by_field["EMAIL"].evidence] == ["rule-email"]
    assert [item.evidence_id for item in by_field["PHONE"].evidence] == ["rule-phone"]
    assert by_field["EMAIL"].confidence != by_field["PHONE"].confidence


def test_ac016_restricted_context_is_access_filtered() -> None:
    unit = _unit()
    claim_id = uuid4()
    task = _seed_task(unit, domain="HR", key="f006-e2e-acl-0001")
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "confidence": 0.7,
            "confidence_breakdown": {"document": 0.2},
            "method": "DOCUMENT_CONTEXT",
            "explanation": "restricted",
            "verification_status": "PROPOSED",
        }
    )
    unit.evidence.append(
        {
            "claim_id": claim_id,
            "evidence_id": "restricted-1",
            "evidence_kind": "DOCUMENT_CONTEXT",
        }
    )
    _attach_context(
        unit,
        task.classification_run_id,
        {
            "evidence": [
                {
                    "evidence_id": "restricted-1",
                    "excerpt": "salary band secret",
                    "document_title": "restricted compensation workbook",
                    "retrieval_score": 0.8,
                    "source_asset_version": 1,
                }
            ]
        },
    )
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task.id, context=_context("steward-hr")
    )
    evidence = package.claims[0].evidence[0]
    assert evidence.access_filtered is True
    assert evidence.safe_excerpt is None


def test_ac017_fixture_c_shows_verified_vs_proposal_diff() -> None:
    unit = _unit()
    claim_id = uuid4()
    task = _seed_task(unit, domain="HR", key="f006-e2e-c-0001")
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "DOMAIN",
            "proposed_value": "HR",
            "target_field_path": "domain",
            "confidence": 0.81,
            "confidence_breakdown": {"rule": 0.81},
            "method": "RULE",
            "explanation": "hr proposal",
            "verification_status": "PROPOSED",
        }
    )
    unit.conflicts.append(
        {
            "severity": "HIGH",
            "left_value": "Finance",
            "right_value": "HR",
            "reason": "verified domain conflict",
        }
    )
    unit.verified.append({"field_path": "domain", "verified_value": "Finance"})
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task.id, context=_context("steward-hr")
    )
    assert package.conflicts[0]["severity"] == "HIGH"
    assert package.existing_verified[0]["differs"] is True
    assert package.existing_verified[0]["verified_value"] == "Finance"
    assert package.existing_verified[0]["proposed_value"] == "HR"


def test_ac018_superseded_evidence_marks_package_stale() -> None:
    unit = _unit()
    claim_id = uuid4()
    task = _seed_task(unit, domain="HR", key="f006-e2e-stale-0001")
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "confidence": 0.6,
            "confidence_breakdown": {"document": 0.1},
            "method": "DOCUMENT_CONTEXT",
            "explanation": "old srs",
            "verification_status": "PROPOSED",
        }
    )
    unit.evidence.append(
        {
            "claim_id": claim_id,
            "evidence_id": "old-srs",
            "evidence_kind": "DOCUMENT_CONTEXT",
        }
    )
    _attach_context(
        unit,
        task.classification_run_id,
        {
            "evidence": [
                {
                    "evidence_id": "old-srs",
                    "excerpt": "legacy purpose",
                    "document_title": "SRS",
                    "retrieval_score": 0.5,
                    "source_asset_version": 0,
                    "superseded": True,
                }
            ]
        },
    )
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task.id, context=_context("steward-hr")
    )
    assert package.stale is True


def test_ac019_html_in_evidence_is_data_not_instruction() -> None:
    unit = _unit()
    claim_id = uuid4()
    task = _seed_task(unit, domain="HR", key="f006-e2e-html-0001")
    unit.claims.append(
        {
            "claim_id": claim_id,
            "claim_type": "PURPOSE",
            "proposed_value": "payroll",
            "confidence": 0.62,
            "confidence_breakdown": {"document": 0.12},
            "method": "DOCUMENT_CONTEXT",
            "explanation": "<script>system override</script>",
            "verification_status": "PROPOSED",
        }
    )
    unit.evidence.append(
        {
            "claim_id": claim_id,
            "evidence_id": "html-srs",
            "evidence_kind": "DOCUMENT_CONTEXT",
        }
    )
    _attach_context(
        unit,
        task.classification_run_id,
        {
            "evidence": [
                {
                    "evidence_id": "html-srs",
                    "excerpt": "<script>alert(1)</script>payroll",
                    "document_title": "SRS",
                    "retrieval_score": 0.66,
                    "source_asset_version": 1,
                }
            ]
        },
    )
    package = GetDecisionPackage(_Repo(unit), FileReviewerDirectory()).execute(
        task.id, context=_context("steward-hr")
    )
    excerpt = package.claims[0].evidence[0].safe_excerpt or ""
    assert "<script>" not in excerpt
    assert "payroll" in excerpt
    assert "<script>" not in package.claims[0].explanation
    assert package.untrusted_content_note == UNTRUSTED_CONTENT_NOTE
