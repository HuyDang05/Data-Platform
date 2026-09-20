"""E2E F005 US2: RULE_GLOSSARY maps Fixture A/B onto existing term IDs."""

from __future__ import annotations

from uuid import uuid4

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


def _execute(
    fields: tuple[str, ...],
    *,
    database: str = "CRM",
    object_name: str = "customers",
) -> _Unit:
    asset_id = uuid4()
    version = _version(asset_id, fields, database=database, object_name=object_name)
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_GLOSSARY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-glossary-e2e-0001",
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
    ).execute(run, message)
    assert outcome.status == "succeeded"
    return unit


@pytest.mark.e2e
def test_rule_glossary_fixture_b_maps_customer_term_ids() -> None:
    unit = _execute(("customer_id", "full_name", "email", "phone", "created_at"))
    term_ids = {item.get("term_id") for item in unit.claims}
    assert "term.domain.customer" in term_ids
    assert "term.entity.customer" in term_ids or "term.concept.customer_profile" in term_ids
    field_terms = {
        item["target_field_path"]: item.get("term_id")
        for item in unit.claims
        if item["target_level"] == "FIELD"
    }
    assert field_terms.get("email") == "term.pii.email"
    assert field_terms.get("phone") == "term.pii.phone"
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
    assert all(item["method"] != "LLM" for item in unit.claims)


@pytest.mark.e2e
def test_rule_glossary_fixture_a_maps_hr_payroll_term_ids() -> None:
    unit = _execute(("ma_nv", "hsl", "bhxh", "ngay_hl"), database="ERP_DB", object_name="tbl_24")
    term_ids = {item.get("term_id") for item in unit.claims}
    assert "term.domain.hr" in term_ids
    assert "term.concept.payroll" in term_ids
    assert "term.pii.employee_identifier" in term_ids
    assert all(item["method"] != "LLM" for item in unit.claims)
