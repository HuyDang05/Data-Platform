"""Contract: LLM adapters emit no tool fields; method=LLM only after a succeeded stage."""

from __future__ import annotations

import json
from collections.abc import Mapping
from uuid import uuid4

import httpx
import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    LlmStageStatus,
    create_classification_run,
)
from data_platform.layer1.domain.llm_output import OUTPUT_SCHEMA_VERSION
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
from data_platform.layer1.infrastructure.llm.openai_compatible import OpenAiCompatibleLlmClassifier
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _Repo,
    _running,
    _Source,
    _Unit,
    _version,
)


class _Scripted:
    profile_id = "llm.scripted.v1"

    def __init__(self, responses: list[Mapping[str, object]]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def is_enabled(self) -> bool:
        return True

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]:
        del prompt
        self.calls += 1
        return self._responses.pop(0)


def _run(*, llm: object) -> _Unit:
    asset_id = uuid4()
    version = _version(
        asset_id,
        ("ma_nv", "hsl", "bhxh", "ngay_hl"),
        database="ERP_DB",
        object_name="tbl_24",
    )
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-llm-contract-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        None,
        llm,  # type: ignore[arg-type]
    ).execute(run, message)
    assert outcome.status == "succeeded"
    return unit


@pytest.mark.contract
def test_fake_and_openai_requests_have_no_tool_fields() -> None:
    fake = FakeStructuredLlmClassifier().complete({"prompt_id": "prompt-classify-f005.v1"})
    assert "tools" not in fake
    assert "tool_calls" not in fake
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "schema_version": OUTPUT_SCHEMA_VERSION,
                                    "claims": [
                                        {
                                            "claim_type": "DOMAIN",
                                            "proposed_value": "HR",
                                            "term_id": "term.domain.hr",
                                            "target_level": "ASSET",
                                            "target_field_path": None,
                                            "explanation": "HR",
                                            "evidence_ids": ["ev"],
                                            "confidence": 0.7,
                                            "verification_status": "PROPOSED",
                                        }
                                    ],
                                }
                            )
                        }
                    }
                ]
            },
        )

    result = OpenAiCompatibleLlmClassifier(
        base_url="https://llm.example.test",
        transport=httpx.MockTransport(handler),
    ).complete({"instructions": "json object only"})
    body = captured["body"]
    assert isinstance(body, dict)
    assert "tools" not in body
    assert "tool_choice" not in body
    assert body["response_format"]["type"] == "json_object"
    assert "tools" not in result


@pytest.mark.contract
def test_method_llm_only_when_stage_succeeded() -> None:
    unit = _run(llm=FakeStructuredLlmClassifier())
    proposal = next(iter(unit.proposals.values()))
    assert proposal["llm_stage_status"] == LlmStageStatus.SUCCEEDED.value
    assert any(item["method"] == "LLM" for item in unit.claims)

    invalid = _run(
        llm=_Scripted(
            [
                {"claims": [{"claim_type": "NOPE"}]},
                {"claims": [{"claim_type": "NOPE"}]},
            ]
        )
    )
    bad = next(iter(invalid.proposals.values()))
    assert bad["llm_stage_status"] == LlmStageStatus.INVALID.value
    assert all(item["method"] != "LLM" for item in invalid.claims)
    assert any(item["method"] in {"RULE", "GLOSSARY"} for item in invalid.claims)
