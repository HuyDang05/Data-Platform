"""Deterministic F005 rule engine: PII, HR payroll names, and credential-like safety."""

from __future__ import annotations

from uuid import UUID, uuid4

from data_platform.layer1.domain.rules import evaluate_rules
from data_platform.layer1.domain.safety import FieldObservation, detect_credential_like

RUN_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa01")


def _fields(*names: str, comment: str | None = None) -> tuple[FieldObservation, ...]:
    return tuple(FieldObservation(name=name, comment=comment) for name in names)


def test_email_and_phone_pii_signals_are_emitted() -> None:
    signals = evaluate_rules(_fields("email", "phone", "created_at"), run_id=RUN_ID)
    kinds = {(item.target_field_path, item.proposed_value, item.claim_type) for item in signals}
    assert ("email", "email", "PII") in kinds
    assert ("phone", "phone number", "PII") in kinds
    assert all(item.rule_id.startswith("rules-f005-v1.") for item in signals)
    assert all("LLM" not in item.rule_id for item in signals)


def test_hr_payroll_field_names_emit_employee_and_insurance_signals() -> None:
    signals = evaluate_rules(_fields("ma_nv", "hsl", "bhxh", "ngay_hl"), run_id=RUN_ID)
    by_field = {item.target_field_path: item for item in signals}
    assert by_field["ma_nv"].proposed_value == "employee identifier"
    assert by_field["hsl"].claim_type == "BUSINESS_CONCEPT"
    assert by_field["bhxh"].proposed_value == "social insurance contribution"


def test_credential_like_safety_is_fail_closed_and_not_llm() -> None:
    hits = detect_credential_like(
        (
            FieldObservation(
                name="token_hint",
                comment="connection",
                sample_pattern="F005_SYNTHETIC_API_KEY_NOT_A_SECRET",
            ),
        )
    )
    assert hits and hits[0].decision == "BLOCKED"
    assert hits[0].reason_code.startswith("CREDENTIAL_LIKE")
    assert "llm" not in hits[0].detector.lower()


def test_same_fingerprint_inputs_yield_identical_rule_signals() -> None:
    fields = _fields("email", "phone", "full_name", "customer_id")
    first = evaluate_rules(fields, run_id=RUN_ID)
    second = evaluate_rules(fields, run_id=RUN_ID)
    assert first == second
    other = evaluate_rules(fields, run_id=uuid4())
    assert [item.rule_id for item in first] == [item.rule_id for item in other]
    assert {item.signal_id for item in first} != {item.signal_id for item in other}
