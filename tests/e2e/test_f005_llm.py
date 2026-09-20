"""E2E F005 US4: FULL fake Fixture A structured proposal without tools or VERIFIED."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID, uuid4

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
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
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

PACKAGE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")


def _payload(asset_id: UUID) -> dict[str, object]:
    return {
        "tenant_id": TENANT,
        "target_asset_id": str(asset_id),
        "target_asset_version": 1,
        "result_status": "SUCCEEDED",
        "evidence": [
            {
                "evidence_id": "ev-hr",
                "excerpt": "Tu dien nhan su HR Payroll bang luong ma_nv hsl bhxh",
                "retrieval_score": 0.91,
                "source_asset_version": 1,
            }
        ],
    }


@dataclass
class _FakePackage:
    retrieval_id: UUID
    payload: dict[str, object]

    def model_dump(self, mode: str = "json") -> dict[str, object]:
        del mode
        return self.payload


class _Retriever:
    def __init__(self, package: _FakePackage) -> None:
        self.calls = 0
        self.package = package

    def execute(self, body: object, *, context: object) -> _FakePackage:
        del context
        self.calls += 1
        payload = dict(self.package.payload)
        target = getattr(body, "target_asset_id", None)
        if target is not None:
            payload["target_asset_id"] = str(target)
            payload["target_asset_version"] = int(getattr(body, "target_asset_version", 1))
        return _FakePackage(self.package.retrieval_id, payload)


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


def _classify(
    *,
    fields: tuple[str, ...] = ("ma_nv", "hsl", "bhxh", "ngay_hl"),
    llm: object | None = None,
) -> tuple[_Unit, object]:
    asset_id = uuid4()
    version = _version(asset_id, fields, database="ERP_DB", object_name="tbl_24")
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-llm-e2e-0001",
        versions=default_component_versions(context_package_id=PACKAGE_ID),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    payload = _payload(asset_id)
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
        packages={PACKAGE_ID: payload},
    )
    adapter = llm if llm is not None else FakeStructuredLlmClassifier()
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        _Retriever(_FakePackage(uuid4(), payload)),  # type: ignore[arg-type]
        adapter,  # type: ignore[arg-type]
    ).execute(run, message)
    assert outcome.status == "succeeded"
    return unit, adapter


@pytest.mark.e2e
def test_full_fake_fixture_a_structured_proposal() -> None:
    unit, adapter = _classify()
    assert isinstance(adapter, FakeStructuredLlmClassifier)
    assert adapter.calls == 1
    proposal = next(iter(unit.proposals.values()))
    assert proposal["llm_stage_status"] == LlmStageStatus.SUCCEEDED.value
    term_ids = {item.get("term_id") for item in unit.claims}
    assert "term.domain.hr" in term_ids
    assert "term.concept.payroll" in term_ids
    assert "term.entity.employee_compensation_record" in term_ids
    assert any(item["method"] == "LLM" for item in unit.claims)
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
    assert all("tools" not in item for item in unit.claims)


@pytest.mark.e2e
def test_secret_gate_does_not_call_llm() -> None:
    llm = FakeStructuredLlmClassifier()
    unit, adapter = _classify(fields=("api_key", "ma_nv"), llm=llm)
    assert adapter.calls == 0
    proposal = next(iter(unit.proposals.values()))
    assert proposal["state"] == "BLOCKED"
    assert proposal["llm_stage_status"] == LlmStageStatus.NOT_REQUESTED.value
    assert all(item["method"] != "LLM" for item in unit.claims)


@pytest.mark.e2e
def test_invalid_after_repair_keeps_deterministic_claims() -> None:
    scripted = _Scripted(
        [
            {"tools": [{"name": "create_return"}], "claims": []},
            {"claims": [{"claim_type": "DOMAIN", "verification_status": "VERIFIED"}]},
        ]
    )
    unit, adapter = _classify(llm=scripted)
    assert adapter.calls == 2
    proposal = next(iter(unit.proposals.values()))
    assert proposal["llm_stage_status"] == LlmStageStatus.INVALID.value
    assert all(item["method"] != "LLM" for item in unit.claims)
    assert any(item["method"] in {"RULE", "GLOSSARY"} for item in unit.claims)
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
