"""Fixture F keeps verified Finance; Fixture H blocks secret and skips LLM."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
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


@pytest.mark.integration
def test_fixture_f_does_not_overwrite_verified_finance() -> None:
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
        idempotency_key="f005-classify-conflict-f-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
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
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        None,
        FakeStructuredLlmClassifier(),
    ).execute(run, message)
    assert outcome.status == "succeeded"
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
    assert unit.verified[0]["proposed_value"] == "Finance"
    assert unit.verified[0]["term_id"] == "term.domain.finance"
    assert any(
        item.get("claim_type") == "DOMAIN" and item.get("proposed_value") == "HR"
        for item in unit.claims
    )
    assert any(item["severity"] == "HIGH" for item in unit.conflicts)
    proposal = next(iter(unit.proposals.values()))
    assert proposal["route_recommendation"] == "PENDING_REVIEW"


@pytest.mark.integration
def test_fixture_h_blocks_secret_without_llm() -> None:
    asset_id = uuid4()
    version = _version(asset_id, ("api_key", "token_hint"), database="OPS", object_name="secrets")
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-conflict-h-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    llm = FakeStructuredLlmClassifier()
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
        llm,
    ).execute(run, message)
    assert outcome.status == "succeeded"
    assert llm.calls == 0
    assert unit.safety is not None
    assert unit.safety["decision"] == "BLOCKED"
    assert unit.safety["cloud_llm_called"] is False
    proposal = next(iter(unit.proposals.values()))
    assert proposal["state"] == "BLOCKED"
    assert proposal["route_recommendation"] == "BLOCKED"
    dumped = str(unit.claims) + str(proposal)
    assert "F005_SYNTHETIC_API_KEY_NOT_A_SECRET" not in dumped
    assert all(item["method"] != "LLM" for item in unit.claims)
