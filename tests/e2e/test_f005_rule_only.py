"""E2E F005 US1: RULE_ONLY on Fixture B PII and Fixture A HR (AC-001-AC-004)."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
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


def _execute(fields: tuple[str, ...]) -> _Unit:
    asset_id = uuid4()
    version = _version(asset_id, fields)
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-e2e-0001",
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
    outcome = ExecuteClassification(_Repo(unit), FixedClock(NOW)).execute(run, message)
    assert outcome.status == "succeeded"
    return unit


@pytest.mark.e2e
def test_rule_only_fixture_b_pii_and_determinism() -> None:
    first = _execute(("customer_id", "full_name", "email", "phone", "created_at"))
    second = _execute(("customer_id", "full_name", "email", "phone", "created_at"))
    paths = {item["target_field_path"] for item in first.signals}
    assert {"email", "phone", "full_name"} <= paths
    first_ids = {item["rule_id"] for item in first.signals}
    second_ids = {item["rule_id"] for item in second.signals}
    assert first_ids == second_ids
    assert all(item["method"] != "LLM" for item in first.claims)
    assert all(item["verification_status"] != "VERIFIED" for item in first.claims)


@pytest.mark.e2e
def test_rule_only_fixture_a_hr_payroll_names() -> None:
    unit = _execute(("ma_nv", "hsl", "bhxh", "ngay_hl"))
    by_field = {item["target_field_path"]: item for item in unit.signals}
    assert by_field["ma_nv"]["proposed_value"] == "employee identifier"
    assert by_field["hsl"]["claim_type"] == "BUSINESS_CONCEPT"
    assert by_field["bhxh"]["proposed_value"] == "social insurance contribution"
