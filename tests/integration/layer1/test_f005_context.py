"""RULE_GLOSSARY_CONTEXT attaches per-claim F004 evidence and expands once."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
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

PACKAGE_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")


def _package_payload(asset_id: UUID) -> dict[str, object]:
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
            },
            {
                "evidence_id": "ev-customer",
                "excerpt": "Customer 360 email phone profile",
                "retrieval_score": 0.8,
                "source_asset_version": 1,
            },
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


def _classify(
    *,
    package: dict[str, object] | None,
    retriever: _Retriever | None = None,
    package_id: UUID | None = PACKAGE_ID,
) -> _Unit:
    asset_id = uuid4()
    payload = None if package is None else {**package, "target_asset_id": str(asset_id)}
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
        mode=ClassificationMode.RULE_GLOSSARY_CONTEXT,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-context-0001",
        versions=default_component_versions(context_package_id=package_id if payload else None),
        now=NOW,
        schema_fingerprint="e" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
        packages={} if payload is None or package_id is None else {package_id: payload},
    )
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        retriever,  # type: ignore[arg-type]
    ).execute(run, message)
    assert outcome.status == "succeeded"
    return unit


@pytest.mark.integration
def test_fixture_a_attaches_distinct_evidence_ids_per_claim() -> None:
    unit = _classify(package=_package_payload(uuid4()))
    context_links = [item for item in unit.evidence if item["evidence_kind"] == "CONTEXT_CHUNK"]
    by_claim: dict[str, set[str]] = {}
    for item in context_links:
        by_claim.setdefault(str(item["claim_id"]), set()).add(str(item["evidence_id"]))
    assert by_claim
    assert all(len(ids) >= 1 for ids in by_claim.values())
    attached = {evidence_id for ids in by_claim.values() for evidence_id in ids}
    assert "ev-hr" in attached
    shared = set.intersection(*by_claim.values()) if len(by_claim) > 1 else attached
    assert shared <= {"ev-hr"}


@pytest.mark.integration
def test_context_not_found_does_not_invent_citations() -> None:
    unit = _classify(package=None, package_id=None)
    stored = next(iter(unit.classifications.values()))
    assert stored.degraded_execution is True
    assert stored.error_code == "CONTEXT_NOT_FOUND"
    assert all(item["evidence_kind"] != "CONTEXT_CHUNK" for item in unit.evidence)


@pytest.mark.integration
def test_missing_context_triggers_one_expanded_retrieval() -> None:
    retrieval_id = uuid4()
    retriever = _Retriever(
        _FakePackage(retrieval_id, _package_payload(uuid4())),
    )
    unit = _classify(package=None, package_id=None, retriever=retriever)
    stored = next(iter(unit.classifications.values()))
    assert retriever.calls == 1
    assert stored.expanded_retrieval_id == retrieval_id
