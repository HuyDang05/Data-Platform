"""F005 structured LLM output validation and a single repair attempt."""

from __future__ import annotations

from collections.abc import Mapping

from data_platform.layer1.contracts.errors import Layer1V5ErrorCode
from data_platform.layer1.domain.llm_output import complete_with_repair, validate_llm_output
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier

TERMS = ("term.domain.hr", "term.concept.payroll", "term.pii.employee_identifier")
FIELDS = ("ma_nv", "hsl")


def _claim(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "claim_type": "DOMAIN",
        "proposed_value": "HR",
        "term_id": "term.domain.hr",
        "target_level": "ASSET",
        "target_field_path": None,
        "explanation": "HR payroll table",
        "evidence_ids": ["ev-hr"],
        "confidence": 0.8,
        "verification_status": "PROPOSED",
    }
    payload.update(overrides)
    return payload


def _output(
    *claims: Mapping[str, object], extra: Mapping[str, object] | None = None
) -> dict[str, object]:
    body: dict[str, object] = {"claims": [dict(item) for item in claims]}
    if extra:
        body.update(extra)
    return body


class _Scripted:
    profile_id = "llm.scripted.v1"

    def __init__(self, responses: list[Mapping[str, object]]) -> None:
        self._responses = list(responses)
        self.calls = 0
        self.prompts: list[Mapping[str, object]] = []

    def is_enabled(self) -> bool:
        return True

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]:
        self.calls += 1
        self.prompts.append(prompt)
        return self._responses.pop(0)


def test_valid_schema_is_accepted() -> None:
    parsed = validate_llm_output(
        _output(_claim()),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert parsed.ok
    assert parsed.accepted[0].term_id == "term.domain.hr"


def test_enum_range_and_unknown_field_are_rejected() -> None:
    bad_enum = validate_llm_output(
        _output(_claim(claim_type="TABLE")),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert not bad_enum.ok
    range_error = validate_llm_output(
        _output(_claim(confidence=1.4)),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert not range_error.ok
    unknown_field = validate_llm_output(
        _output(_claim(target_level="FIELD", target_field_path="not_a_column")),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert "unknown_field" in unknown_field.rejected


def test_unmapped_term_is_rejected() -> None:
    parsed = validate_llm_output(
        _output(_claim(term_id="term.domain.invented")),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert not parsed.ok
    assert parsed.error_code == Layer1V5ErrorCode.UNMAPPED_TERM.value
    assert "UNMAPPED_TERM" in parsed.rejected


def test_verified_status_is_rejected() -> None:
    parsed = validate_llm_output(
        _output(_claim(verification_status="VERIFIED")),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert not parsed.ok
    assert "verified_forbidden" in parsed.rejected


def test_tools_payload_is_invalid() -> None:
    parsed = validate_llm_output(
        _output(_claim(), extra={"tools": [{"name": "create_return"}]}),
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert parsed.error_code == Layer1V5ErrorCode.LLM_OUTPUT_INVALID.value
    assert "tools_forbidden" in parsed.rejected


def test_repair_is_attempted_once_then_accepted() -> None:
    classifier = _Scripted(
        [
            _output(_claim(), extra={"tools": [{"name": "sql"}]}),
            _output(_claim()),
        ]
    )
    parsed, calls = complete_with_repair(
        classifier,
        {"prompt_id": "prompt-classify-f005.v1"},
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert calls == 2
    assert classifier.calls == 2
    assert parsed.ok
    assert classifier.prompts[1]["repair"] is True


def test_invalid_after_repair_keeps_error() -> None:
    classifier = _Scripted(
        [
            _output(_claim(claim_type="NOT_A_TYPE")),
            _output(_claim(verification_status="VERIFIED")),
        ]
    )
    parsed, calls = complete_with_repair(
        classifier,
        {"prompt_id": "prompt-classify-f005.v1"},
        known_term_ids=TERMS,
        known_field_paths=FIELDS,
    )
    assert calls == 2
    assert not parsed.ok
    assert parsed.error_code == Layer1V5ErrorCode.LLM_OUTPUT_INVALID.value


def test_fake_adapter_returns_fixture_a_without_tools() -> None:
    payload = FakeStructuredLlmClassifier().complete({})
    assert "tools" not in payload
    assert "tool_calls" not in payload
    types = {item["claim_type"] for item in payload["claims"]}  # type: ignore[index]
    assert {"DOMAIN", "BUSINESS_CONCEPT", "BUSINESS_ENTITY", "PII"} <= types
    assert all(item["verification_status"] != "VERIFIED" for item in payload["claims"])  # type: ignore[index]
