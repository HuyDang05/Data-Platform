"""Versioned quality rule, result, adjudication and report contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import ActorAttestationV1, ExactRefV1, PagedSetRefV1, ReasonCode


class QualityRuleV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    rule_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    checksum: Sha256
    target_kinds: tuple[str, ...] = Field(min_length=1)
    applicability_predicate_ref: ExactRefV1
    dimension: Literal[
        "COMPLETENESS",
        "VALIDITY_SCHEMA",
        "CONSISTENCY_REFERENTIAL",
        "UNIQUENESS",
        "TIMELINESS",
        "EVIDENCE_SUPPORT",
        "LINEAGE",
        "POLICY_CONFIDENCE",
    ]
    severity: Literal["INFO", "WARNING", "ERROR", "CRITICAL"]
    blocking: bool
    waiver_policy: Literal["NEVER", "AUTHORIZED_REVIEW"]
    implementation_ref: ExactRefV1
    required_input_roles: tuple[str, ...]
    expected_evidence_roles: tuple[str, ...]
    score_weight: int = Field(default=1, ge=1)
    remediation: Literal["REVIEW", "REWORK", "QUARANTINE", "RETRY_TECHNICAL"]


class QualityRuleResultV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    result_id: str = Field(min_length=1, max_length=128)
    evaluation_id: str = Field(min_length=1, max_length=128)
    target_ref: ExactRefV1
    rule_ref: ExactRefV1
    status: Literal["PASS", "WARN", "FAIL", "NOT_APPLICABLE", "ERROR"]
    observed_ref: ExactRefV1 | None = None
    expected_ref: ExactRefV1 | None = None
    evidence_refs: tuple[ExactRefV1, ...] = ()
    reason_codes: tuple[ReasonCode, ...] = ()
    score_bp: int | None = Field(default=None, ge=0, le=10000)
    duration_ms: int = Field(ge=0)
    evaluated_at: datetime


class RuleAdjudicationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    adjudication_id: str = Field(min_length=1, max_length=128)
    target_ref: ExactRefV1
    rule_result_ref: ExactRefV1
    actor: ActorAttestationV1
    reason_code: ReasonCode
    evidence_refs: tuple[ExactRefV1, ...] = Field(min_length=1)
    scope_ref: ExactRefV1
    expires_at: datetime | None = None
    checksum: Sha256


class QualityReportV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    report_id: str = Field(min_length=1, max_length=128)
    organization_id: str = Field(min_length=1, max_length=64)
    evaluation_id: str = Field(min_length=1, max_length=128)
    generation: int = Field(ge=0)
    target_set_ref: ExactRefV1
    rule_bundle_ref: ExactRefV1
    formula_ref: ExactRefV1
    rule_results_ref: PagedSetRefV1
    per_dimension_scores: dict[str, int]
    machine_quality_score_bp: int | None = Field(default=None, ge=0, le=10000)
    adjudicated_quality_score_bp: int | None = Field(default=None, ge=0, le=10000)
    blocking_failures: tuple[ExactRefV1, ...] = ()
    unresolved_review_requirements: tuple[ExactRefV1, ...] = ()
    decision: Literal["PASS", "REVIEW_REQUIRED", "FAIL"]
    gate_reason_codes: tuple[ReasonCode, ...]
    evaluation_state: Literal["EVALUATING", "COMPLETE", "TECHNICAL_ERROR"]
    report_checksum: Sha256


__all__ = ["QualityReportV1", "QualityRuleResultV1", "QualityRuleV1", "RuleAdjudicationV1"]
