"""Semantic classification run identity, modes, stages, and fingerprints."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

_FINGERPRINT = re.compile(r"^[a-f0-9]{64}$")


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


class ClassificationMode(StrEnum):
    RULE_ONLY = "RULE_ONLY"
    RULE_GLOSSARY = "RULE_GLOSSARY"
    RULE_GLOSSARY_CONTEXT = "RULE_GLOSSARY_CONTEXT"
    FULL = "FULL"


class ClassificationStage(StrEnum):
    QUEUED = "QUEUED"
    RULES_RUNNING = "RULES_RUNNING"
    GLOSSARY_RUNNING = "GLOSSARY_RUNNING"
    CONTEXT_READY = "CONTEXT_READY"
    LLM_RUNNING = "LLM_RUNNING"
    VALIDATING = "VALIDATING"
    SUCCEEDED = "SUCCEEDED"
    PARTIAL_SUCCESS = "PARTIAL_SUCCESS"
    NEEDS_MORE_CONTEXT = "NEEDS_MORE_CONTEXT"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


class ClaimVerificationStatus(StrEnum):
    UNVERIFIED = "UNVERIFIED"
    PROPOSED = "PROPOSED"
    BLOCKED = "BLOCKED"


class LlmStageStatus(StrEnum):
    NOT_REQUESTED = "NOT_REQUESTED"
    SKIPPED_POLICY = "SKIPPED_POLICY"
    SUCCEEDED = "SUCCEEDED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"
    TIMEOUT = "TIMEOUT"


LLM_FALLBACK_ERROR_CODES: dict[LlmStageStatus, str] = {
    LlmStageStatus.SKIPPED_POLICY: "LLM_BLOCKED_BY_POLICY",
    LlmStageStatus.INVALID: "LLM_OUTPUT_INVALID",
    LlmStageStatus.UNAVAILABLE: "LLM_UNAVAILABLE",
    LlmStageStatus.TIMEOUT: "LLM_TIMEOUT",
}


def llm_fallback_required(mode: ClassificationMode, status: LlmStageStatus) -> bool:
    return mode is ClassificationMode.FULL and status not in {
        LlmStageStatus.NOT_REQUESTED,
        LlmStageStatus.SUCCEEDED,
    }


def llm_fallback_effective_mode(current: ClassificationMode) -> ClassificationMode:
    if current is ClassificationMode.RULE_ONLY:
        return ClassificationMode.RULE_ONLY
    if current is ClassificationMode.RULE_GLOSSARY:
        return ClassificationMode.RULE_GLOSSARY
    return ClassificationMode.RULE_GLOSSARY_CONTEXT


def non_llm_method(claim: Mapping[str, object]) -> str:
    method = str(claim.get("method") or "NON_LLM")
    if method != "LLM":
        return method
    breakdown = claim.get("confidence_breakdown") or {}
    parts = [
        name
        for name in ("rule", "glossary", "document")
        if float((breakdown.get(name) if isinstance(breakdown, Mapping) else 0) or 0) > 0
    ]
    if len(parts) >= 2:
        return "ENSEMBLE"
    if parts == ["glossary"]:
        return "GLOSSARY"
    if parts == ["rule"]:
        return "RULE"
    if parts == ["document"]:
        return "DOCUMENT_CONTEXT"
    return "NON_LLM"


def apply_llm_fallback_methods(claims: list[dict[str, object]]) -> None:
    for claim in claims:
        claim["method"] = non_llm_method(claim)


@dataclass(frozen=True, slots=True)
class ComponentVersionSet:
    rule_version: str
    glossary_version: str
    context_package_id: UUID | None
    context_fingerprint: str | None
    prompt_template_version: str
    output_schema_version: str
    llm_provider_profile: str | None
    llm_model_version: str | None

    def __post_init__(self) -> None:
        if (
            self.context_fingerprint is not None
            and _FINGERPRINT.fullmatch(self.context_fingerprint) is None
        ):
            raise ValueError("context fingerprint must be SHA-256")


@dataclass(frozen=True, slots=True)
class ClassificationRun:
    id: UUID
    tenant_id: str
    source_id: UUID
    asset_id: UUID
    asset_version: int
    mode: ClassificationMode
    effective_mode: ClassificationMode
    degraded_execution: bool
    stage: ClassificationStage
    input_fingerprint: str
    policy_version: str
    versions: ComponentVersionSet
    idempotency_key: str
    initiated_by: str
    error_code: str | None
    created_at: datetime
    updated_at: datetime
    expanded_retrieval_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.asset_version < 1:
            raise ValueError("asset version must be positive")
        if _FINGERPRINT.fullmatch(self.input_fingerprint) is None:
            raise ValueError("input fingerprint must be SHA-256")
        _aware(self.created_at, "created_at")
        _aware(self.updated_at, "updated_at")
        if self.mode is ClassificationMode.FULL and (
            self.effective_mode is not ClassificationMode.FULL and not self.degraded_execution
        ):
            raise ValueError("FULL mode with a reduced effective mode must mark degraded execution")

    def with_stage(
        self,
        stage: ClassificationStage,
        *,
        now: datetime,
        error_code: str | None = None,
    ) -> ClassificationRun:
        _aware(now, "updated_at")
        allowed = _TRANSITIONS.get(self.stage, frozenset())
        if stage not in allowed:
            raise ValueError(f"invalid classification stage transition {self.stage} -> {stage}")
        if error_code is None:
            return replace(self, stage=stage, updated_at=now)
        return replace(self, stage=stage, updated_at=now, error_code=error_code)

    def mark_degraded(
        self,
        *,
        now: datetime,
        effective_mode: ClassificationMode,
        error_code: str | None = None,
    ) -> ClassificationRun:
        _aware(now, "updated_at")
        return replace(
            self,
            degraded_execution=True,
            effective_mode=effective_mode,
            updated_at=now,
            error_code=error_code if error_code is not None else self.error_code,
        )

    def with_expanded_retrieval(self, retrieval_id: UUID, *, now: datetime) -> ClassificationRun:
        _aware(now, "updated_at")
        return replace(self, expanded_retrieval_id=retrieval_id, updated_at=now)


_TRANSITIONS: dict[ClassificationStage, frozenset[ClassificationStage]] = {
    ClassificationStage.QUEUED: frozenset(
        {
            ClassificationStage.RULES_RUNNING,
            ClassificationStage.CANCEL_REQUESTED,
            ClassificationStage.FAILED,
            ClassificationStage.TIMED_OUT,
        }
    ),
    ClassificationStage.RULES_RUNNING: frozenset(
        {
            ClassificationStage.GLOSSARY_RUNNING,
            ClassificationStage.CONTEXT_READY,
            ClassificationStage.VALIDATING,
            ClassificationStage.SUCCEEDED,
            ClassificationStage.PARTIAL_SUCCESS,
            ClassificationStage.BLOCKED,
            ClassificationStage.FAILED,
            ClassificationStage.CANCEL_REQUESTED,
            ClassificationStage.TIMED_OUT,
        }
    ),
    ClassificationStage.GLOSSARY_RUNNING: frozenset(
        {
            ClassificationStage.CONTEXT_READY,
            ClassificationStage.VALIDATING,
            ClassificationStage.SUCCEEDED,
            ClassificationStage.PARTIAL_SUCCESS,
            ClassificationStage.BLOCKED,
            ClassificationStage.FAILED,
            ClassificationStage.CANCEL_REQUESTED,
            ClassificationStage.TIMED_OUT,
        }
    ),
    ClassificationStage.CONTEXT_READY: frozenset(
        {
            ClassificationStage.LLM_RUNNING,
            ClassificationStage.VALIDATING,
            ClassificationStage.NEEDS_MORE_CONTEXT,
            ClassificationStage.SUCCEEDED,
            ClassificationStage.PARTIAL_SUCCESS,
            ClassificationStage.BLOCKED,
            ClassificationStage.FAILED,
            ClassificationStage.CANCEL_REQUESTED,
            ClassificationStage.TIMED_OUT,
        }
    ),
    ClassificationStage.LLM_RUNNING: frozenset(
        {
            ClassificationStage.VALIDATING,
            ClassificationStage.PARTIAL_SUCCESS,
            ClassificationStage.FAILED,
            ClassificationStage.CANCEL_REQUESTED,
            ClassificationStage.TIMED_OUT,
            ClassificationStage.BLOCKED,
        }
    ),
    ClassificationStage.VALIDATING: frozenset(
        {
            ClassificationStage.SUCCEEDED,
            ClassificationStage.PARTIAL_SUCCESS,
            ClassificationStage.NEEDS_MORE_CONTEXT,
            ClassificationStage.BLOCKED,
            ClassificationStage.FAILED,
            ClassificationStage.CANCEL_REQUESTED,
        }
    ),
    ClassificationStage.CANCEL_REQUESTED: frozenset({ClassificationStage.CANCELLED}),
}


def classification_input_fingerprint(
    *,
    asset_id: UUID,
    asset_version: int,
    mode: ClassificationMode,
    schema_fingerprint: str,
    profile_fingerprint: str,
    glossary_version: str,
    context_fingerprint: str | None,
    rule_version: str,
    policy_version: str,
    prompt_template_version: str,
    output_schema_version: str,
    llm_model_version: str | None,
) -> str:
    canonical = json.dumps(
        {
            "asset_id": str(asset_id),
            "asset_version": asset_version,
            "context_fingerprint": context_fingerprint,
            "glossary_version": glossary_version,
            "llm_model_version": llm_model_version,
            "mode": mode.value,
            "output_schema_version": output_schema_version,
            "policy_version": policy_version,
            "profile_fingerprint": profile_fingerprint,
            "prompt_template_version": prompt_template_version,
            "rule_version": rule_version,
            "schema_fingerprint": schema_fingerprint,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def create_classification_run(
    *,
    tenant_id: str,
    source_id: UUID,
    asset_id: UUID,
    asset_version: int,
    mode: ClassificationMode,
    policy_version: str,
    initiated_by: str,
    idempotency_key: str,
    versions: ComponentVersionSet,
    now: datetime,
    run_id: UUID | None = None,
    degraded_execution: bool = False,
    effective_mode: ClassificationMode | None = None,
    schema_fingerprint: str | None = None,
    profile_fingerprint: str | None = None,
) -> ClassificationRun:
    fingerprint = classification_input_fingerprint(
        asset_id=asset_id,
        asset_version=asset_version,
        mode=mode,
        schema_fingerprint=schema_fingerprint or "0" * 64,
        profile_fingerprint=profile_fingerprint or "0" * 64,
        glossary_version=versions.glossary_version,
        context_fingerprint=versions.context_fingerprint,
        rule_version=versions.rule_version,
        policy_version=policy_version,
        prompt_template_version=versions.prompt_template_version,
        output_schema_version=versions.output_schema_version,
        llm_model_version=versions.llm_model_version,
    )
    return ClassificationRun(
        id=run_id or uuid4(),
        tenant_id=tenant_id,
        source_id=source_id,
        asset_id=asset_id,
        asset_version=asset_version,
        mode=mode,
        effective_mode=effective_mode or mode,
        degraded_execution=degraded_execution,
        stage=ClassificationStage.QUEUED,
        input_fingerprint=fingerprint,
        policy_version=policy_version,
        versions=versions,
        idempotency_key=idempotency_key,
        initiated_by=initiated_by,
        error_code=None,
        created_at=now,
        updated_at=now,
    )
