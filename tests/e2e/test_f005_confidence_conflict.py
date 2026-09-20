"""E2E F005 US5: Fixture A ensemble, F verified conflict, G no-evidence cap, H safety."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
from data_platform.layer1.domain.confidence import NO_EVIDENCE_CAP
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
        self.package = package

    def execute(self, body: object, *, context: object) -> _FakePackage:
        del context
        payload = dict(self.package.payload)
        target = getattr(body, "target_asset_id", None)
        if target is not None:
            payload["target_asset_id"] = str(target)
        return _FakePackage(self.package.retrieval_id, payload)


def _execute(
    *,
    mode: ClassificationMode,
    fields: tuple[str, ...],
    database: str,
    object_name: str,
    llm: object | None = None,
    verified: list[dict[str, object]] | None = None,
    package: bool = False,
) -> _Unit:
    asset_id = uuid4()
    version = _version(asset_id, fields, database=database, object_name=object_name)
    payload = _payload(asset_id) if package else None
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=mode,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-us5-e2e-0001",
        versions=default_component_versions(
            context_package_id=PACKAGE_ID if payload is not None else None
        ),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
        packages={} if payload is None else {PACKAGE_ID: payload},
        verified=verified or [],
    )
    retriever = None
    if payload is not None:
        retriever = _Retriever(_FakePackage(uuid4(), payload))
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        retriever,  # type: ignore[arg-type]
        llm,  # type: ignore[arg-type]
    ).execute(run, message)
    assert outcome.status == "succeeded"
    return unit


@pytest.mark.e2e
def test_fixture_a_claim_level_breakdown_and_evidence() -> None:
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("ma_nv", "hsl", "bhxh", "ngay_hl"),
        database="ERP_DB",
        object_name="tbl_24",
        llm=FakeStructuredLlmClassifier(),
        package=True,
    )
    term_ids = {item.get("term_id") for item in unit.claims}
    assert "term.domain.hr" in term_ids
    assert "term.concept.payroll" in term_ids
    assert "term.entity.employee_compensation_record" in term_ids
    linked = {str(item["claim_id"]) for item in unit.evidence}
    for claim in unit.claims:
        breakdown = claim["confidence_breakdown"]
        assert isinstance(breakdown, dict)
        assert {"rule", "glossary", "document", "llm_self", "cap_applied"} <= set(breakdown)
        assert str(claim["claim_id"]) in linked
        assert claim["verification_status"] != "VERIFIED"
    proposal = next(iter(unit.proposals.values()))
    summary = float(proposal["summary_confidence"] or 0.0)
    weakest = min(float(item["confidence"]) for item in unit.claims)
    assert weakest <= summary


@pytest.mark.e2e
def test_fixture_f_verified_finance_high_conflict() -> None:
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("ma_nv", "hsl", "bhxh", "ngay_hl"),
        database="ERP_DB",
        object_name="tbl_24",
        llm=FakeStructuredLlmClassifier(),
        verified=[
            {
                "annotation_id": "ann-finance",
                "claim_type": "DOMAIN",
                "proposed_value": "Finance",
                "term_id": "term.domain.finance",
                "target_level": "ASSET",
                "target_field_path": None,
            }
        ],
    )
    assert unit.verified[0]["proposed_value"] == "Finance"
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
    assert any(item["severity"] == "HIGH" for item in unit.conflicts)
    proposal = next(iter(unit.proposals.values()))
    assert proposal["route_recommendation"] == "PENDING_REVIEW"


@pytest.mark.e2e
def test_fixture_g_no_invented_domain_and_no_evidence_cap() -> None:
    unit = _execute(
        mode=ClassificationMode.RULE_ONLY,
        fields=("col_x", "col_y"),
        database="X",
        object_name="tbl_zz",
    )
    assert all(item.get("claim_type") not in {"DOMAIN", "BUSINESS_CONCEPT"} for item in unit.claims)
    assert all(float(item["confidence"]) <= NO_EVIDENCE_CAP for item in unit.claims)


@pytest.mark.e2e
def test_fixture_h_safety_beats_llm() -> None:
    llm = FakeStructuredLlmClassifier()
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("api_key",),
        database="OPS",
        object_name="tokens",
        llm=llm,
    )
    assert llm.calls == 0
    assert unit.safety is not None
    assert unit.safety["decision"] == "BLOCKED"
    assert unit.safety["cloud_llm_called"] is False
    proposal = next(iter(unit.proposals.values()))
    assert proposal["route_recommendation"] == "BLOCKED"
    assert all(item.get("proposed_value") != "PUBLIC" for item in unit.claims)
