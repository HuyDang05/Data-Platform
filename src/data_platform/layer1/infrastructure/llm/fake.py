"""Deterministic structured LLM for test/demo FULL runs (Fixture A)."""

from __future__ import annotations

from collections.abc import Mapping

from data_platform.layer1.domain.llm_output import OUTPUT_SCHEMA_VERSION

FAKE_LLM_PROFILE = "llm.fake-structured.v1"


class FakeStructuredLlmClassifier:
    """Returns Fixture A claims. Never includes tools or live I/O."""

    profile_id = FAKE_LLM_PROFILE

    def __init__(self) -> None:
        self.calls = 0

    def is_enabled(self) -> bool:
        return True

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]:
        del prompt
        self.calls += 1
        return {
            "schema_version": OUTPUT_SCHEMA_VERSION,
            "claims": [
                {
                    "claim_type": "DOMAIN",
                    "proposed_value": "HR",
                    "term_id": "term.domain.hr",
                    "target_level": "ASSET",
                    "target_field_path": None,
                    "explanation": "Payroll table in HR schema.",
                    "evidence_ids": ["rule", "glossary", "context"],
                    "confidence": 0.9,
                    "verification_status": "PROPOSED",
                },
                {
                    "claim_type": "BUSINESS_CONCEPT",
                    "proposed_value": "Payroll",
                    "term_id": "term.concept.payroll",
                    "target_level": "ASSET",
                    "target_field_path": None,
                    "explanation": "bang_luong maps to Payroll.",
                    "evidence_ids": ["glossary"],
                    "confidence": 0.88,
                    "verification_status": "PROPOSED",
                },
                {
                    "claim_type": "BUSINESS_ENTITY",
                    "proposed_value": "Employee Compensation Record",
                    "term_id": "term.entity.employee_compensation_record",
                    "target_level": "ASSET",
                    "target_field_path": None,
                    "explanation": "Employee compensation record.",
                    "evidence_ids": ["glossary"],
                    "confidence": 0.86,
                    "verification_status": "PROPOSED",
                },
                {
                    "claim_type": "PII",
                    "proposed_value": "employee identifier",
                    "term_id": "term.pii.employee_identifier",
                    "target_level": "FIELD",
                    "target_field_path": "ma_nv",
                    "explanation": "ma_nv is an employee identifier.",
                    "evidence_ids": ["rule"],
                    "confidence": 0.92,
                    "verification_status": "PROPOSED",
                },
            ],
        }
