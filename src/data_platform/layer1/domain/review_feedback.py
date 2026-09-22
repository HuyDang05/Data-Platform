"""Safe FeedbackRecord after a human decision. No secret or raw restricted sample."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer1.domain.retrieval import is_secret_term
from data_platform.layer1.domain.review_decision import ReviewAction, ReviewDecision
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.shared.observability.redaction import REDACTED, redact

_DROP_KEYS = frozenset(
    {
        "excerpt",
        "safe_excerpt",
        "sample",
        "raw_sample",
        "raw",
        "password",
        "token",
        "secret",
        "private_key",
        "authorization",
    }
)


def _safe_label(value: object) -> str:
    text = "" if value is None else str(value)
    if not text.strip():
        return ""
    if is_secret_term(text):
        return REDACTED
    sanitized = redact(text)
    return text if not isinstance(sanitized, str) else sanitized


def _duration_seconds(task: ReviewTask, occurred_at: datetime) -> float:
    start = task.claimed_at or task.created_at
    delta = occurred_at - start
    return max(0.0, delta.total_seconds())


def _final_value(decision: ReviewDecision, claim: Mapping[str, object]) -> str | None:
    claim_id = UUID(str(claim["claim_id"]))
    if decision.action is ReviewAction.REJECT:
        return None
    if decision.action is ReviewAction.REQUEST_MORE_CONTEXT:
        return None
    for annotation in decision.annotations:
        if annotation.claim_id == claim_id:
            return _safe_label(annotation.verified_value)
    return _safe_label(claim.get("proposed_value"))


def _evidence_ids(
    evidence_links: Sequence[Mapping[str, object]], claim_id: str
) -> list[str]:
    return [
        str(item.get("evidence_id") or "")
        for item in evidence_links
        if str(item.get("claim_id")) == claim_id and item.get("evidence_id")
    ]


def sanitize_feedback_payload(payload: Mapping[str, object]) -> dict[str, object]:
    cleaned = redact(dict(payload))
    if not isinstance(cleaned, dict):
        return {}
    return _drop_forbidden(cleaned)


def _drop_forbidden(value: object) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _drop_forbidden(item)
            for key, item in value.items()
            if str(key).casefold() not in _DROP_KEYS
        }
    if isinstance(value, list):
        return [_drop_forbidden(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class FeedbackRecord:
    id: UUID
    tenant_id: str
    decision_id: UUID
    task_id: UUID
    payload: dict[str, object]
    created_at: datetime

    def as_record(self) -> dict[str, object]:
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "decision_id": self.decision_id,
            "task_id": self.task_id,
            "payload": dict(self.payload),
            "created_at": self.created_at,
        }


def create_feedback_record(
    task: ReviewTask,
    decision: ReviewDecision,
    *,
    claims: Sequence[Mapping[str, object]],
    evidence_links: Sequence[Mapping[str, object]] = (),
    conflicts: Sequence[Mapping[str, object]] = (),
    component_versions: Mapping[str, str] | None = None,
) -> FeedbackRecord:
    claim_rows = []
    for claim in claims:
        claim_id = str(claim["claim_id"])
        claim_rows.append(
            {
                "claim_id": claim_id,
                "claim_type": str(claim.get("claim_type") or ""),
                "proposed_value": _safe_label(claim.get("proposed_value")),
                "final_value": _final_value(decision, claim),
                "confidence": float(claim.get("confidence") or 0.0),
                "evidence_ids": _evidence_ids(evidence_links, claim_id),
            }
        )
    severities = [str(item.get("severity") or "") for item in conflicts if item.get("severity")]
    payload = sanitize_feedback_payload(
        {
            "tenant_id": task.tenant_id,
            "asset_id": str(task.asset_id),
            "asset_version": task.asset_version,
            "task_id": str(task.id),
            "decision_id": str(decision.id),
            "action": decision.action.value,
            "rejection": (
                None
                if decision.action is not ReviewAction.REJECT
                else _safe_label(decision.reason)
            ),
            "claims": claim_rows,
            "corrections": [
                {
                    "field_path": item.field_path,
                    "reason": _safe_label(item.reason),
                    "category": "FIELD_CORRECTION",
                }
                for item in decision.corrections
            ],
            "fingerprints": {
                "input_fingerprint": task.input_fingerprint,
                "evidence_fingerprint": task.evidence_fingerprint,
                "policy_version": task.policy_version,
            },
            "component_versions": dict(component_versions or {}),
            "conflict_severity": max(severities, default=None),
            "review_duration_seconds": _duration_seconds(task, decision.occurred_at),
        }
    )
    return FeedbackRecord(
        id=uuid4(),
        tenant_id=task.tenant_id,
        decision_id=decision.id,
        task_id=task.id,
        payload=payload,
        created_at=decision.occurred_at,
    )
