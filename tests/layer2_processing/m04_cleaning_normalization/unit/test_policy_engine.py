from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m02_ingestion.public.v1 import BsonValueV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    FieldNormalizationResult,
    normalize_field,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.policy_catalog import (
    build_development_policy_catalog,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    FieldState,
    RawEvidenceReferenceV1,
)

ARTIFACT = ImmutableArtifactReferenceV1(
    artifact_id=UUID("00000000-0000-4000-8000-000000009901"),
    artifact_kind="RAW_ENVELOPE_COLLECTION",
    artifact_version=1,
    checksum_sha256="9" * 64,
)


def _run(rule_id: str, raw: BsonValueV1 | None) -> FieldNormalizationResult:
    assignment = build_development_policy_catalog("org").resolve(
        "org", "default-processing-policy", "1.0", "source", "asset", "RAW_ENVELOPE_COLLECTION"
    )
    rule = next(item for item in assignment.mapping.rules if item.rule_id == rule_id)
    return normalize_field(
        organization_id="org",
        scope="source:asset",
        source_identity="record-1",
        source_path=rule.source_paths[0],
        raw=raw,
        rule=rule,
        policy=assignment.normalization,
        policy_binding_checksum=assignment.mapping.policy_checksum,
        evidence=RawEvidenceReferenceV1(
            upstream_artifact=ARTIFACT,
            source_identity="record-1",
            source_path=rule.source_paths[0],
            raw_value_checksum=None if raw is None else "a" * 64,
        ),
    )


def test_customer_policy_normalizes_identifier_email_phone_temporal_money_and_enum() -> None:
    cases = {
        "customer-code": ("  KH-0001 ", "KH-0001"),
        "email": ("An.Nguyen@GMAIL.COM", "An.Nguyen@gmail.com"),
        "phone": ("0912 345 678", "+84912345678"),
        "created-at": ("2026-10-30T15:30:00+0700", "2026-10-30T08:30:00Z"),
        "balance": ("1.234,56", "1234.56"),
        "status": ("active", "ACTIVE"),
    }
    for rule_id, (raw, expected) in cases.items():
        result = _run(rule_id, BsonValueV1(type="STRING", value=raw))
        assert result.field.state == FieldState.VALID
        assert result.field.value is not None
        assert result.field.value.value == expected
        assert result.field.mapping_rule_id == rule_id
        assert result.field.field_checksum
        assert result.events


@pytest.mark.parametrize(
    ("raw", "state"),
    [
        (None, FieldState.MISSING),
        (BsonValueV1(type="NULL"), FieldState.EXPLICIT_NULL),
        (BsonValueV1(type="STRING", value=""), FieldState.EMPTY),
        (BsonValueV1(type="STRING", value="   "), FieldState.EMPTY),
        (BsonValueV1(type="ARRAY", values=()), FieldState.EMPTY),
        (BsonValueV1(type="DOCUMENT", entries=()), FieldState.EMPTY),
    ],
)
def test_null_semantics_are_not_collapsed(raw: BsonValueV1 | None, state: FieldState) -> None:
    result = _run("legacy-name", raw)
    assert result.field.state == state
    assert result.field.value is None


def test_invalid_email_is_not_downgraded_to_valid_text() -> None:
    result = _run("email", BsonValueV1(type="STRING", value="not-an-email"))
    assert result.field.state == FieldState.INVALID
    assert result.field.value is None
    assert result.observations[0].code.value == "INVALID_FORMAT"
    assert "not-an-email" not in result.observations[0].model_dump_json()


def test_policy_replay_is_deterministic() -> None:
    raw = BsonValueV1(type="STRING", value="  KH-0001 ")
    assert _run("customer-code", raw) == _run("customer-code", raw)


def test_development_catalog_can_bind_the_active_workflow_policy() -> None:
    catalog = build_development_policy_catalog(
        "org",
        workflow_policy_id="thesis-m01-m05-v1",
        workflow_policy_version="1.0",
    )

    assignment = catalog.resolve(
        "org",
        "thesis-m01-m05-v1",
        "1.0",
        "source",
        "asset",
        "DOCUMENT_EXTRACTION_BATCH",
    )

    assert assignment.mapping.input_kind.value == "DOCUMENT_EXTRACTION_BATCH"


def test_development_catalog_wildcard_policy_is_safe_for_local_tenants() -> None:
    catalog = build_development_policy_catalog("*", workflow_policy_id="thesis-m01-m05-v1")

    assignment = catalog.resolve(
        "thesis-org",
        "thesis-m01-m05-v1",
        "1.0",
        "source",
        "asset",
        "RAW_ENVELOPE_BATCH",
    )

    assert assignment.mapping.input_kind.value == "RAW_ENVELOPE_BATCH"
