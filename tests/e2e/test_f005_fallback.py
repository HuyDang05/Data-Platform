"""E2E F005 US6: FULL with disabled LLM keeps deterministic claims; cancel has no proposal."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.llm_classifier import DisabledLlmClassifier
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.get_classification import (
    CancelClassification,
    GetClassificationProposal,
)
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.contracts.errors import ClassificationContractError, Layer1V5ErrorCode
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
    _context,
    _Repo,
    _running,
    _Source,
    _Unit,
    _version,
)


def _full_unit() -> tuple[_Unit, object, object]:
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
        idempotency_key="f005-classify-fallback-e2e-0001",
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
    return unit, run, message


@pytest.mark.e2e
def test_full_disabled_keeps_deterministic_proposal() -> None:
    unit, run, message = _full_unit()
    first = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        None,
        DisabledLlmClassifier(),
    ).execute(run, message)
    assert first.status == "succeeded"
    stored = next(iter(unit.classifications.values()))
    assert stored.degraded_execution is True
    assert stored.effective_mode is not ClassificationMode.FULL
    assert stored.stage is ClassificationStage.PARTIAL_SUCCESS
    proposal = next(iter(unit.proposals.values()))
    assert proposal["llm_stage_status"] == LlmStageStatus.SKIPPED_POLICY.value
    assert any(item.get("term_id") == "term.domain.hr" for item in unit.claims)
    assert all(item["method"] != "LLM" for item in unit.claims)
    assert len(unit.proposals) == 1


@pytest.mark.e2e
def test_cancelled_run_has_no_valid_proposal() -> None:
    unit, run, _message = _full_unit()
    CancelClassification(
        CancelOperation(_Repo(unit), FixedClock(NOW)),
        _Repo(unit),
        FixedClock(NOW),
    ).execute(run.id, _context())
    with pytest.raises(ClassificationContractError) as error:
        GetClassificationProposal(_Repo(unit)).execute(run.id, _context())
    assert error.value.code == Layer1V5ErrorCode.CANCELLED
    stored = next(iter(unit.classifications.values()))
    assert stored.stage is not ClassificationStage.SUCCEEDED
