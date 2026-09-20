"""Deterministic first-party rule engine `rules-f005-v1`."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid5

from data_platform.layer1.domain.safety import FieldObservation

RULE_VERSION = "rules-f005-v1"
_SIGNAL_NAMESPACE = UUID("a5c00500-0000-4000-8000-000000000005")

_PII_EMAIL = ("email", "e_mail", "mail")
_PII_PHONE = ("phone", "tel", "mobile", "sdt")
_PII_NAME = ("full_name", "fullname", "hoten", "ho_ten")
_PII_CUSTOMER_ID = ("customer_id", "cust_id", "makh")
_HR_FIELDS: dict[str, tuple[str, str, str]] = {
    "ma_nv": ("PII", "employee identifier", "rules-f005-v1.hr.employee_id"),
    "hsl": ("BUSINESS_CONCEPT", "payroll salary scale", "rules-f005-v1.hr.salary_scale"),
    "bhxh": ("PII", "social insurance contribution", "rules-f005-v1.hr.social_insurance"),
}


@dataclass(frozen=True, slots=True)
class RuleSignal:
    signal_id: UUID
    rule_id: str
    rule_version: str
    claim_type: str
    target_level: str
    target_field_path: str | None
    proposed_value: str
    score: float
    evidence_ref: str
    explanation: str

    def as_record(self, *, created_at: datetime) -> dict[str, object]:
        return {
            "signal_id": self.signal_id,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "claim_type": self.claim_type,
            "target_level": self.target_level,
            "target_field_path": self.target_field_path,
            "proposed_value": self.proposed_value,
            "score": self.score,
            "evidence_ref": self.evidence_ref,
            "explanation": self.explanation,
            "created_at": created_at,
        }


def _name_key(name: str) -> str:
    return name.strip().lower()


def _contains_token(name: str, tokens: Sequence[str]) -> bool:
    key = _name_key(name)
    compact = key.replace("_", "")
    return any(token in key or token.replace("_", "") in compact for token in tokens)


def _signal(
    *,
    run_id: UUID,
    rule_id: str,
    claim_type: str,
    field_path: str,
    proposed_value: str,
    score: float,
    explanation: str,
    rule_version: str,
) -> RuleSignal:
    return RuleSignal(
        signal_id=uuid5(_SIGNAL_NAMESPACE, f"{run_id}:{rule_id}:{field_path}"),
        rule_id=rule_id,
        rule_version=rule_version,
        claim_type=claim_type,
        target_level="FIELD",
        target_field_path=field_path,
        proposed_value=proposed_value,
        score=score,
        evidence_ref=f"rule:{rule_id}:{field_path}",
        explanation=explanation,
    )


def evaluate_rules(
    fields: Sequence[FieldObservation],
    *,
    run_id: UUID,
    rule_version: str = RULE_VERSION,
) -> tuple[RuleSignal, ...]:
    """Emit deterministic RuleSignals from technical field names and comments."""
    signals: list[RuleSignal] = []
    for field in fields:
        key = _name_key(field.name)
        if _contains_token(field.name, _PII_EMAIL):
            signals.append(
                _signal(
                    run_id=run_id,
                    rule_id="rules-f005-v1.pii.email",
                    claim_type="PII",
                    field_path=field.name,
                    proposed_value="email",
                    score=0.92,
                    explanation="Field name matches a deterministic email PII pattern.",
                    rule_version=rule_version,
                )
            )
        if _contains_token(field.name, _PII_PHONE):
            signals.append(
                _signal(
                    run_id=run_id,
                    rule_id="rules-f005-v1.pii.phone",
                    claim_type="PII",
                    field_path=field.name,
                    proposed_value="phone number",
                    score=0.9,
                    explanation="Field name matches a deterministic phone PII pattern.",
                    rule_version=rule_version,
                )
            )
        if key in _PII_NAME or _contains_token(field.name, _PII_NAME):
            signals.append(
                _signal(
                    run_id=run_id,
                    rule_id="rules-f005-v1.pii.personal_name",
                    claim_type="PII",
                    field_path=field.name,
                    proposed_value="personal name",
                    score=0.84,
                    explanation="Field name matches a personal-name identifier pattern.",
                    rule_version=rule_version,
                )
            )
        if key in _PII_CUSTOMER_ID or _contains_token(field.name, _PII_CUSTOMER_ID):
            signals.append(
                _signal(
                    run_id=run_id,
                    rule_id="rules-f005-v1.pii.customer_identifier",
                    claim_type="PII",
                    field_path=field.name,
                    proposed_value="customer identifier",
                    score=0.8,
                    explanation="Field name matches a customer identifier pattern.",
                    rule_version=rule_version,
                )
            )
        hr = _HR_FIELDS.get(key)
        if hr is not None:
            claim_type, proposed, rule_id = hr
            signals.append(
                _signal(
                    run_id=run_id,
                    rule_id=rule_id,
                    claim_type=claim_type,
                    field_path=field.name,
                    proposed_value=proposed,
                    score=0.88,
                    explanation="Field name matches the HR/Payroll technical dictionary.",
                    rule_version=rule_version,
                )
            )
    return tuple(sorted(signals, key=lambda item: (item.rule_id, item.target_field_path or "")))
