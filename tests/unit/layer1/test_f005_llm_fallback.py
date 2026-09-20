"""LLM fallback: skip/invalid stages never persist method=LLM."""

from __future__ import annotations

from data_platform.layer1.domain.classification import (
    ClassificationMode,
    LlmStageStatus,
    apply_llm_fallback_methods,
    llm_fallback_effective_mode,
    llm_fallback_required,
    non_llm_method,
)
from data_platform.layer1.domain.llm_output import complete_with_repair


class _Scripted:
    profile_id = "llm.scripted.v1"

    def __init__(self, responses: list[dict[str, object]]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def is_enabled(self) -> bool:
        return True

    def complete(self, prompt: object) -> dict[str, object]:
        del prompt
        self.calls += 1
        return self._responses.pop(0)


def test_skip_and_invalid_require_fallback_not_full_effective_mode() -> None:
    assert llm_fallback_required(ClassificationMode.FULL, LlmStageStatus.SKIPPED_POLICY)
    assert llm_fallback_required(ClassificationMode.FULL, LlmStageStatus.INVALID)
    assert not llm_fallback_required(ClassificationMode.FULL, LlmStageStatus.SUCCEEDED)
    assert not llm_fallback_required(ClassificationMode.RULE_ONLY, LlmStageStatus.SKIPPED_POLICY)
    assert llm_fallback_effective_mode(ClassificationMode.FULL) is (
        ClassificationMode.RULE_GLOSSARY_CONTEXT
    )


def test_invalid_after_repair_does_not_count_as_llm_success() -> None:
    parsed, calls = complete_with_repair(
        _Scripted(
            [
                {"tools": [{"name": "sql"}], "claims": []},
                {"claims": [{"claim_type": "NOPE"}]},
            ]
        ),
        {"prompt_id": "prompt-classify-f005.v1"},
        known_term_ids=("term.domain.hr",),
        known_field_paths=("ma_nv",),
    )
    assert calls == 2
    assert not parsed.ok
    assert llm_fallback_required(ClassificationMode.FULL, LlmStageStatus.INVALID)


def test_fallback_rewrites_llm_method_to_ensemble_or_non_llm() -> None:
    claims = [
        {
            "method": "LLM",
            "confidence_breakdown": {
                "rule": 0.3,
                "glossary": 0.25,
                "document": 0.0,
                "llm_self": 0.2,
            },
        },
        {
            "method": "LLM",
            "confidence_breakdown": {
                "rule": 0.0,
                "glossary": 0.0,
                "document": 0.0,
                "llm_self": 0.2,
            },
        },
        {
            "method": "RULE",
            "confidence_breakdown": {
                "rule": 0.3,
                "glossary": 0.0,
                "document": 0.0,
                "llm_self": 0.0,
            },
        },
    ]
    apply_llm_fallback_methods(claims)
    assert claims[0]["method"] == "ENSEMBLE"
    assert claims[1]["method"] == "NON_LLM"
    assert claims[2]["method"] == "RULE"
    assert all(item["method"] != "LLM" for item in claims)
    assert non_llm_method(claims[0]) == "ENSEMBLE"
