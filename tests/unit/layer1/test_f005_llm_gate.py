"""F005 LLM safety gate: secrets skip LLM; restricted samples stay out of prompts."""

from __future__ import annotations

import json

from data_platform.layer1.domain.llm_gate import llm_gate_allows, prompt_safe_fields
from data_platform.layer1.domain.safety import FieldObservation
from data_platform.layer1.infrastructure.llm.prompt_classify_f005_v1 import assemble_classify_prompt


def test_secret_pattern_blocks_llm() -> None:
    allowed, reason = llm_gate_allows(
        (
            FieldObservation(
                name="token_hint",
                comment="connection",
                sample_pattern="F005_SYNTHETIC_API_KEY_NOT_A_SECRET",
            ),
        )
    )
    assert allowed is False
    assert reason is not None
    assert reason.startswith("CREDENTIAL_LIKE")


def test_restricted_sample_never_enters_prompt() -> None:
    fields = (
        FieldObservation(
            name="email",
            comment="customer mail",
            sample_pattern="user@example.com",
        ),
    )
    prompt = assemble_classify_prompt(
        fields=fields,
        glossary_candidates=(),
        evidence_excerpts=({"evidence_id": "ev-1", "excerpt": "HR payroll"},),
        known_term_ids=("term.domain.hr",),
        known_field_paths=("email",),
    )
    dumped = json.dumps(prompt)
    assert "user@example.com" not in dumped
    assert "sample_pattern" not in dumped
    assert all("sample_pattern" not in item for item in prompt_safe_fields(fields))
    assert prompt["prompt_id"] == "prompt-classify-f005.v1"
