"""FULL + disabled LLM keeps deterministic output and does not fail the operation."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.llm_classifier import DisabledLlmClassifier
from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    ClassificationStage,
    LlmStageStatus,
    create_classification_run,
)
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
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


@pytest.mark.integration
def test_full_disabled_llm_degrades_without_failing_operation() -> None:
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
        idempotency_key="f005-classify-fallback-0001",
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
    unit.operations[run.id] = run
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        None,
        DisabledLlmClassifier(),
    ).execute(run, message)
    assert outcome.status == "succeeded"
    stored = next(iter(unit.classifications.values()))
    assert stored.degraded_execution is True
    assert stored.effective_mode is ClassificationMode.RULE_GLOSSARY
    assert stored.stage is ClassificationStage.PARTIAL_SUCCESS
    proposal = next(iter(unit.proposals.values()))
    assert proposal["llm_stage_status"] == LlmStageStatus.SKIPPED_POLICY.value
    assert any(item["method"] in {"RULE", "GLOSSARY", "ENSEMBLE"} for item in unit.claims)
    assert all(item["method"] != "LLM" for item in unit.claims)
    assert unit.completed[0][0] == "success"
