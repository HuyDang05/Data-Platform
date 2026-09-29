"""NormalizedCustomerRecordV1 matches the reviewed JSON Schema."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from pydantic import ValidationError
from scripts.verify_contracts import F009_NORMALIZED_SCHEMA, load_json_schema

from data_platform.layer2.contracts.v1.normalized_record import NormalizedCustomerRecordV1
from data_platform.layer2.domain.normalization import normalize_customer_record
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from unit.layer2.conftest_f008 import ASSET_ID, NOW, SOURCE_ID, TENANT
from unit.layer2.gold_customers_f009 import gold_customer_rows


@pytest.mark.contract
def test_normalized_customer_record_validates_schema_and_model() -> None:
    schema = load_json_schema(F009_NORMALIZED_SCHEMA)
    payload = normalize_customer_record(
        gold_customer_rows()[0],
        tenant_id=TENANT,
        run_id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
        step_id=UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"),
        batch_sequence=1,
        source_id=SOURCE_ID,
        asset_id=ASSET_ID,
        asset_version=1,
        profile=load_extraction_profile(),
        observed_at=NOW,
    )
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)
    record = NormalizedCustomerRecordV1.model_validate(payload)
    dumped = record.model_dump(mode="json")
    assert dumped["schema_version"] == "1.0"
    assert "password" not in dumped
    assert dumped["quality_disposition"] in {
        "ACCEPTED",
        "ACCEPTED_WITH_WARNINGS",
        "QUARANTINED",
        "REJECTED_DUPLICATE",
    }


@pytest.mark.contract
def test_normalized_record_rejects_extra_properties() -> None:
    payload = normalize_customer_record(
        gold_customer_rows()[0],
        tenant_id=TENANT,
        run_id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
        step_id=UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"),
        batch_sequence=1,
        source_id=SOURCE_ID,
        asset_id=ASSET_ID,
        asset_version=1,
        profile=load_extraction_profile(),
        observed_at=datetime(2026, 9, 28, 8, 0, tzinfo=UTC),
    )
    payload["merged_entity_id"] = "nope"
    with pytest.raises(ValidationError):
        NormalizedCustomerRecordV1.model_validate(payload)
    schema = load_json_schema(F009_NORMALIZED_SCHEMA)
    with pytest.raises(JsonSchemaValidationError):
        Draft202012Validator(schema).validate(payload)
