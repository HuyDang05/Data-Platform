"""Cancelled classification must not emit SUCCEEDED after a late LLM callback."""

from __future__ import annotations

from collections.abc import Mapping
from uuid import uuid4

import pytest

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
    create_classification_run,
)
from data_platform.layer1.domain.operation import OperationState
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
from data_platform.layer1.workers.classify_asset_task import ClassifyAssetTaskHandler
from data_platform.layer1.workers.operation_task import OperationWorkerOutcome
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


class _LateCancelLlm:
    profile_id = "llm.late-cancel.v1"

    def __init__(self, unit: _Unit, run_id: object) -> None:
        self._unit = unit
        self._run_id = run_id
        self.calls = 0

    def is_enabled(self) -> bool:
        return True

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]:
        del prompt
        self.calls += 1
        current = self._unit.operations[self._run_id]  # type: ignore[index]
        self._unit.operations[self._run_id] = current.request_cancel(now=NOW).cancel(now=NOW)
        return FakeStructuredLlmClassifier().complete({})


@pytest.mark.integration
def test_worker_skips_cancelled_run() -> None:
    asset_id = uuid4()
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-cancel-worker-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("ma_nv",), database="ERP_DB", object_name="tbl_24")},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, message = _running(asset_id, classification)
    cancelled = run.request_cancel(now=NOW).cancel(now=NOW)
    handler = ClassifyAssetTaskHandler(ExecuteClassification(_Repo(unit), FixedClock(NOW)))
    outcome = handler.execute(cancelled, message)
    assert isinstance(outcome, OperationWorkerOutcome)
    assert outcome.status == "terminal"
    stored = next(iter(unit.classifications.values()))
    assert stored.stage is not ClassificationStage.SUCCEEDED


@pytest.mark.integration
def test_late_llm_callback_does_not_succeed() -> None:
    asset_id = uuid4()
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-cancel-late-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {
            (asset_id, 1): _version(
                asset_id, ("ma_nv", "hsl"), database="ERP_DB", object_name="tbl_24"
            )
        },
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, message = _running(asset_id, classification)
    unit.operations[run.id] = run
    llm = _LateCancelLlm(unit, run.id)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        None,
        llm,  # type: ignore[arg-type]
    ).execute(run, message)
    assert outcome.status == "failed"
    stored = next(iter(unit.classifications.values()))
    assert stored.stage is ClassificationStage.CANCELLED
    assert unit.completed[-1][0] == "failure"
    assert unit.completed[-1][2] == Layer1V5ErrorCode.CANCELLED
    with pytest.raises(ClassificationContractError) as error:
        GetClassificationProposal(_Repo(unit)).execute(run.id, _context())
    assert error.value.code == Layer1V5ErrorCode.CANCELLED


@pytest.mark.integration
def test_cancel_use_case_blocks_proposal() -> None:
    asset_id = uuid4()
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-cancel-api-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("ma_nv",), database="ERP_DB", object_name="tbl_24")},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, _message = _running(asset_id, classification)
    unit.operations[run.id] = run
    CancelClassification(
        CancelOperation(_Repo(unit), FixedClock(NOW)),
        _Repo(unit),
        FixedClock(NOW),
    ).execute(run.id, _context())
    stored = next(iter(unit.classifications.values()))
    assert stored.stage is ClassificationStage.CANCEL_REQUESTED
    assert unit.operations[run.id].state is OperationState.CANCEL_REQUESTED
    with pytest.raises(ClassificationContractError) as error:
        GetClassificationProposal(_Repo(unit)).execute(run.id, _context())
    assert error.value.code == Layer1V5ErrorCode.CANCELLED
