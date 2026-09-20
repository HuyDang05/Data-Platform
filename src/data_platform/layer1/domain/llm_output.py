"""Structured LLM output schema, validation, and a single repair attempt."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from data_platform.layer1.contracts.errors import Layer1V5ErrorCode
from data_platform.layer1.domain.classification import ClassificationRun

OUTPUT_SCHEMA_VERSION = "classification-output-f005.v1"
ALLOWED_CLAIM_TYPES = frozenset(
    {
        "DOMAIN",
        "BUSINESS_CONCEPT",
        "BUSINESS_ENTITY",
        "PURPOSE",
        "SENSITIVITY",
        "PII",
        "DESCRIPTION",
    }
)
ALLOWED_TARGETS = frozenset({"ASSET", "FIELD"})
ALLOWED_VERIFICATION = frozenset({"UNVERIFIED", "PROPOSED", "BLOCKED"})
FORBIDDEN_KEYS = frozenset({"tools", "tool_calls", "function_call", "mcp", "sql"})


class LlmCompleter(Protocol):
    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]: ...


@dataclass(frozen=True, slots=True)
class LlmClaim:
    claim_type: str
    proposed_value: str
    term_id: str | None
    target_level: str
    target_field_path: str | None
    explanation: str
    evidence_ids: tuple[str, ...]
    confidence: float
    verification_status: str


@dataclass(frozen=True, slots=True)
class LlmValidation:
    accepted: tuple[LlmClaim, ...]
    rejected: tuple[str, ...]
    error_code: str | None
    repair_recommended: bool

    @property
    def ok(self) -> bool:
        return self.error_code is None and bool(self.accepted)


def validate_llm_output(
    payload: Mapping[str, object],
    *,
    known_term_ids: Sequence[str],
    known_field_paths: Sequence[str],
) -> LlmValidation:
    rejected: list[str] = []
    if any(key in payload for key in FORBIDDEN_KEYS):
        return LlmValidation(
            (),
            ("tools_forbidden",),
            Layer1V5ErrorCode.LLM_OUTPUT_INVALID.value,
            True,
        )
    claims_raw = payload.get("claims")
    if not isinstance(claims_raw, list) or not claims_raw:
        return LlmValidation(
            (),
            ("claims_missing",),
            Layer1V5ErrorCode.LLM_OUTPUT_INVALID.value,
            True,
        )
    known_terms = frozenset(known_term_ids)
    known_fields = frozenset(known_field_paths)
    accepted: list[LlmClaim] = []
    for raw in claims_raw:
        if not isinstance(raw, Mapping):
            rejected.append("claim_not_object")
            continue
        status = str(raw.get("verification_status") or "PROPOSED")
        if status == "VERIFIED":
            rejected.append("verified_forbidden")
            continue
        claim_type = str(raw.get("claim_type") or "")
        target = str(raw.get("target_level") or "")
        path = raw.get("target_field_path")
        field_path = None if path in {None, ""} else str(path)
        term_id = raw.get("term_id")
        term = None if term_id in {None, ""} else str(term_id)
        try:
            confidence = float(raw.get("confidence") or 0.0)
        except (TypeError, ValueError):
            rejected.append("confidence_invalid")
            continue
        if claim_type not in ALLOWED_CLAIM_TYPES or target not in ALLOWED_TARGETS:
            rejected.append("enum_invalid")
            continue
        if not (0.0 <= confidence <= 1.0):
            rejected.append("confidence_range")
            continue
        if status not in ALLOWED_VERIFICATION:
            rejected.append("verified_forbidden")
            continue
        if target == "FIELD" and (not field_path or field_path not in known_fields):
            rejected.append("unknown_field")
            continue
        if term is not None and term not in known_terms:
            rejected.append("UNMAPPED_TERM")
            continue
        accepted.append(
            LlmClaim(
                claim_type=claim_type,
                proposed_value=str(raw.get("proposed_value") or ""),
                term_id=term,
                target_level=target,
                target_field_path=field_path,
                explanation=str(raw.get("explanation") or ""),
                evidence_ids=tuple(str(item) for item in (raw.get("evidence_ids") or ())),
                confidence=confidence,
                verification_status=status,
            )
        )
    if not accepted:
        code = Layer1V5ErrorCode.LLM_OUTPUT_INVALID.value
        if "UNMAPPED_TERM" in rejected:
            code = Layer1V5ErrorCode.UNMAPPED_TERM.value
        if "verified_forbidden" in rejected:
            code = Layer1V5ErrorCode.LLM_OUTPUT_INVALID.value
        return LlmValidation((), tuple(rejected), code, True)
    return LlmValidation(tuple(accepted), tuple(rejected), None, bool(rejected))


def complete_with_repair(
    classifier: LlmCompleter,
    prompt: Mapping[str, object],
    *,
    known_term_ids: Sequence[str],
    known_field_paths: Sequence[str],
) -> tuple[LlmValidation, int]:
    """Call the classifier; if invalid, repair at most once."""
    first = classifier.complete(prompt)
    parsed = validate_llm_output(
        first, known_term_ids=known_term_ids, known_field_paths=known_field_paths
    )
    if parsed.ok:
        return parsed, 1
    repair_prompt = {
        **dict(prompt),
        "repair": True,
        "previous_output": dict(first),
        "errors": list(parsed.rejected),
    }
    second = classifier.complete(repair_prompt)
    repaired = validate_llm_output(
        second, known_term_ids=known_term_ids, known_field_paths=known_field_paths
    )
    if repaired.ok:
        return repaired, 2
    return (
        LlmValidation(
            (),
            repaired.rejected or parsed.rejected,
            parsed.error_code or repaired.error_code,
            False,
        ),
        2,
    )


def llm_claim_record(
    claim: LlmClaim,
    *,
    claim_id: UUID,
    running: ClassificationRun,
    now: datetime,
    blocked: bool,
) -> dict[str, object]:
    llm_score = round(0.20 * claim.confidence, 4)
    return {
        "claim_id": claim_id,
        "asset_id": running.asset_id,
        "asset_version": running.asset_version,
        "target_level": claim.target_level,
        "target_field_path": claim.target_field_path,
        "claim_type": claim.claim_type,
        "proposed_value": claim.proposed_value,
        "term_id": claim.term_id,
        "term_version": "1" if claim.term_id else None,
        "method": "LLM",
        "confidence": llm_score,
        "confidence_breakdown": {
            "rule": 0.0,
            "glossary": 0.0,
            "document": 0.0,
            "llm_self": llm_score,
            "cap_applied": None,
        },
        "conflict_severity": "NONE",
        "verification_status": "BLOCKED" if blocked else "PROPOSED",
        "explanation": claim.explanation,
        "input_fingerprint": running.input_fingerprint,
        "created_at": now,
    }
