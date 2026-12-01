from __future__ import annotations

from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m02_ingestion.public.v1 import BsonValueV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain.canonicalization import (
    checksum,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain.engine import normalize_field
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.commerce_mappings import (
    COMMERCE_COLLECTIONS,
    COMMERCE_INPUT_KINDS,
    COMMERCE_SCHEMAS,
    build_commerce_mapping_policy,
    commerce_mapping_policy_id,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.policy_catalog import (
    build_development_policy_catalog,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    InputKind,
    MappingRuleV1,
    PhoneOptionsV1,
    RawEvidenceReferenceV1,
    UnknownFieldAction,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.policy_catalog import (
    DEVELOPMENT_COMMERCE_COLLECTIONS,
    InMemoryPolicyCatalog,
    development_commerce_mapping_policy_id,
    seed_development_resolution_catalog,
)

ARTIFACT = ImmutableArtifactReferenceV1(
    artifact_id=UUID(int=1),
    artifact_kind="RAW_ENVELOPE_COLLECTION",
    artifact_version=1,
    checksum_sha256="a" * 64,
)


def _normalize(rule: MappingRuleV1, raw: BsonValueV1 | None) -> tuple[str, object]:
    catalog = build_development_policy_catalog("org")
    policy = catalog.resolve(
        "org", "default-processing-policy", "1.0", "s", "a", "RAW_ENVELOPE_BATCH"
    )
    result = normalize_field(
        organization_id="org",
        scope="scope",
        source_identity="record",
        source_path=rule.source_paths[0],
        raw=raw,
        rule=rule,
        policy=policy.normalization,
        policy_binding_checksum="b" * 64,
        evidence=RawEvidenceReferenceV1(
            upstream_artifact=ARTIFACT,
            source_identity="record",
            source_path=rule.source_paths[0],
        ),
    )
    value = None if result.field.value is None else result.field.value.value
    return result.field.state.value, value


def _rule(collection: str, canonical: str) -> MappingRuleV1:
    policy = build_commerce_mapping_policy(collection, InputKind.RAW_ENVELOPE_COLLECTION)
    return next(rule for rule in policy.rules if rule.canonical_path == canonical)


@pytest.mark.unit
@pytest.mark.parametrize("collection", COMMERCE_COLLECTIONS)
def test_every_collection_has_a_reviewed_complete_schema(collection: str) -> None:
    for input_kind in COMMERCE_INPUT_KINDS:
        policy = build_commerce_mapping_policy(collection, input_kind)
        assert policy.policy_id == commerce_mapping_policy_id(collection, input_kind)
        assert policy.unknown_field_action == UnknownFieldAction.OBSERVE_AND_REVIEW
        assert policy.canonical_schema_id == f"commerce-{collection.replace('_', '-')}"
        paths = [rule.canonical_path for rule in policy.rules]
        assert len(paths) == len(set(paths))
        assert "/source_id" in paths
        assert policy.policy_checksum == checksum(
            "L2-M04-MAPPING-POLICY-V1",
            policy.model_dump(mode="json", exclude={"policy_checksum"}),
        )


@pytest.mark.unit
def test_catalog_selects_collection_schema_by_provider_asset_name() -> None:
    catalog = build_development_policy_catalog("org")
    args = ("org", "default-processing-policy", "1.0", "source", "asset", "RAW_ENVELOPE_COLLECTION")

    orders = catalog.resolve(*args, asset_name="orders")
    unknown = catalog.resolve(*args, asset_name="not_a_commerce_collection")
    unnamed = catalog.resolve(*args)

    assert orders.mapping.policy_id == commerce_mapping_policy_id(
        "orders", InputKind.RAW_ENVELOPE_COLLECTION
    )
    assert unknown.mapping.policy_id == "development-raw_envelope_collection-mapping"
    assert unnamed.mapping.policy_id == unknown.mapping.policy_id
    assert orders.normalization == unnamed.normalization


@pytest.mark.unit
def test_real_commerce_values_normalize_and_planted_defects_stay_invalid() -> None:
    def text(value: str) -> BsonValueV1:
        return BsonValueV1(type="STRING", value=value)

    assert _normalize(_rule("channel_customers", "/created_at"), text("2026-10-03T13:48:50Z")) == (
        "VALID",
        "2026-10-03T13:48:50Z",
    )
    assert _normalize(_rule("channel_customers", "/created_at"), text("31/31/2026"))[0] == "INVALID"
    assert _normalize(_rule("channel_customers", "/phone"), text("0 90001040")) == (
        "VALID",
        "+8490001040",
    )
    assert _normalize(_rule("channel_customers", "/phone"), text("12X"))[0] == "INVALID"
    assert _normalize(_rule("channel_customers", "/email"), text("invalid-1038.test"))[0] == (
        "INVALID"
    )
    assert _normalize(_rule("channel_customers", "/customer_code"), text(" qh-cust-001001 ")) == (
        "VALID",
        "QH-CUST-001001",
    )
    assert _normalize(_rule("order_events", "/event_type"), text("UNKNOWN_X"))[0] == "INVALID"
    assert _normalize(_rule("payments", "/amount"), BsonValueV1(type="INT32", value="600000")) == (
        "VALID",
        "600000",
    )
    assert _normalize(_rule("payments", "/settled_at"), BsonValueV1(type="NULL"))[0] == (
        "EXPLICIT_NULL"
    )
    assert _normalize(_rule("orders", "/price_total"), None)[0] == "MISSING"


@pytest.mark.unit
def test_phone_validation_default_keeps_existing_policy_checksums() -> None:
    assert PhoneOptionsV1(region="VN").model_dump(mode="json") == {"region": "VN"}
    assert PhoneOptionsV1(region="VN", validation="POSSIBLE_NUMBER").model_dump(mode="json") == {
        "region": "VN",
        "validation": "POSSIBLE_NUMBER",
    }


@pytest.mark.unit
def test_m05_assignments_cover_every_commerce_mapping_policy() -> None:
    assert tuple(DEVELOPMENT_COMMERCE_COLLECTIONS) == COMMERCE_COLLECTIONS
    catalog = InMemoryPolicyCatalog()
    seed_development_resolution_catalog(catalog, "org")
    for collection in COMMERCE_COLLECTIONS:
        for input_kind in COMMERCE_INPUT_KINDS:
            policy_id = commerce_mapping_policy_id(collection, input_kind)
            assert policy_id == development_commerce_mapping_policy_id(collection, input_kind.value)
            resolved = catalog.resolve_runtime(
                "org",
                mapping_policy_id=policy_id,
                mapping_policy_version="1.0",
                input_kind=input_kind.value,
                source_id="source",
                asset_id="asset",
            )
            assert resolved.schema.canonical_schema_id == f"commerce-{collection.replace('_', '-')}"
    canonical = {spec.canonical for spec in COMMERCE_SCHEMAS["channel_customers"]}
    assert {
        "/customer_code",
        "/email",
        "/phone",
        "/full_name",
        "/address",
        "/created_at",
    } <= canonical
