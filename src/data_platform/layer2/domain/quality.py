"""Dataset and record quality for F009. Thresholds come from the versioned policy file."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4] / "infra" / "fixtures" / "structured"
DEFAULT_POLICY_PATH = ROOT / "quality-policy-f009-v1.json"
REQUIRED_FIELDS = ("customer_id", "name", "created_at")
OPTIONAL_FIELDS = ("email", "phone", "birth_date")


@dataclass(frozen=True, slots=True)
class QualityPolicy:
    policy_id: str
    policy_version: str
    max_quarantine_ratio: float
    min_accepted_records: int
    future_created_at_tolerance_seconds: int
    quarantine_on_invalid_required: tuple[str, ...]
    field_warning_on_invalid_optional: tuple[str, ...]
    ready_dispositions: tuple[str, ...]
    block_completion_event_on: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class QualityEvaluation:
    records: tuple[dict[str, Any], ...]
    dataset_disposition: str
    accepted_count: int
    warning_count: int
    quarantined_count: int
    duplicate_count: int
    issue_counts_by_rule: dict[str, int]
    quarantine_ratio: float


def load_quality_policy(path: Path = DEFAULT_POLICY_PATH) -> QualityPolicy:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return QualityPolicy(
        policy_id=str(payload["policy_id"]),
        policy_version=str(payload["policy_version"]),
        max_quarantine_ratio=float(payload["max_quarantine_ratio"]),
        min_accepted_records=int(payload["min_accepted_records"]),
        future_created_at_tolerance_seconds=int(payload["future_created_at_tolerance_seconds"]),
        quarantine_on_invalid_required=tuple(
            str(item) for item in payload["quarantine_on_invalid_required"]
        ),
        field_warning_on_invalid_optional=tuple(
            str(item) for item in payload["field_warning_on_invalid_optional"]
        ),
        ready_dispositions=tuple(str(item) for item in payload["ready_dispositions"]),
        block_completion_event_on=tuple(str(item) for item in payload["block_completion_event_on"]),
    )


def _field_state(record: Mapping[str, Any], name: str) -> str:
    field = record.get(name)
    if not isinstance(field, Mapping):
        return "SOURCE_MISSING"
    return str(field.get("state") or "SOURCE_MISSING")


def _required_invalid(record: Mapping[str, Any], field: str) -> bool:
    state = _field_state(record, field)
    if state in {"INVALID", "SOURCE_NULL", "SOURCE_MISSING"}:
        return True
    if field == "name" and state == "PRESENT":
        value = record["name"].get("value")
        return value is None or not str(value).strip()
    return False


def evaluate_quality(
    records: Sequence[Mapping[str, Any]],
    policy: QualityPolicy,
) -> QualityEvaluation:
    issue_counts: dict[str, int] = {}
    seen_ids: set[str] = set()
    updated: list[dict[str, Any]] = []
    accepted = warning = quarantined = duplicate = 0
    for original in records:
        record = dict(original)
        source_id = str(record.get("source_record_id") or "")
        if source_id and source_id in seen_ids:
            record["quality_disposition"] = "REJECTED_DUPLICATE"
            duplicate += 1
            issue_counts["uniqueness-source-record-id"] = (
                issue_counts.get("uniqueness-source-record-id", 0) + 1
            )
            updated.append(record)
            continue
        if source_id:
            seen_ids.add(source_id)
        required_hit = False
        for field in policy.quarantine_on_invalid_required:
            if _required_invalid(record, field):
                required_hit = True
                rule = f"required-{field.replace('_', '-')}"
                issue_counts[rule] = issue_counts.get(rule, 0) + 1
        optional_hit = False
        if not required_hit:
            for field in policy.field_warning_on_invalid_optional:
                if _field_state(record, field) == "INVALID":
                    optional_hit = True
                    rule = f"optional-{field.replace('_', '-')}"
                    issue_counts[rule] = issue_counts.get(rule, 0) + 1
        if required_hit:
            record["quality_disposition"] = "QUARANTINED"
            quarantined += 1
        elif optional_hit:
            record["quality_disposition"] = "ACCEPTED_WITH_WARNINGS"
            warning += 1
        else:
            record["quality_disposition"] = "ACCEPTED"
            accepted += 1
        updated.append(record)
    total = len(updated)
    ratio = 0.0 if total == 0 else quarantined / total
    kept = accepted + warning
    if total == 0 or ratio > policy.max_quarantine_ratio or kept < policy.min_accepted_records:
        disposition = "FAIL"
    elif quarantined > 0 or warning > 0:
        disposition = "PASS_WITH_WARNINGS"
    else:
        disposition = "PASS"
    return QualityEvaluation(
        records=tuple(updated),
        dataset_disposition=disposition,
        accepted_count=accepted,
        warning_count=warning,
        quarantined_count=quarantined,
        duplicate_count=duplicate,
        issue_counts_by_rule=dict(sorted(issue_counts.items())),
        quarantine_ratio=ratio,
    )
