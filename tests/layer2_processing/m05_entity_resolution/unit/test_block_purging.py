from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    FieldState,
    InputKind,
    NormalizationInputBindingV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)
from data_platform.layer2_processing.m05_entity_resolution.composition import (
    build_entity_resolution_runtime,
)
from data_platform.layer2_processing.m05_entity_resolution.domain import keyed_block_digest
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.index.local import (
    LocalBlockingIndex,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.policy_catalog import (
    InMemoryPolicyCatalog,
    development_commerce_mapping_policy_id,
    seed_development_resolution_catalog,
)

ARTIFACT = ImmutableArtifactReferenceV1(
    artifact_id=UUID(int=1),
    artifact_kind="RAW_ENVELOPE_BATCH",
    artifact_version=1,
    checksum_sha256="a" * 64,
)


def _field(index: int, offset: int, path: str, value: str) -> NormalizedFieldV1:
    return NormalizedFieldV1(
        field_id=f"{index * 10 + offset:064x}",
        canonical_path=path,
        state=FieldState.VALID,
        value=NormalizedValueV1(kind=ValueKind.TEXT, value=value),
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=ARTIFACT,
                source_identity=f"source-{index}",
                source_path=path,
                raw_value_checksum=f"{index * 10 + offset + 1:064x}",
            ),
        ),
        mapping_rule_id=path.strip("/"),
        transformation_reason="TEST_FIXTURE",
        field_checksum=f"{index * 10 + offset + 2:064x}",
    )


def _record(
    index: int,
    customer_code: str,
    address: str,
    mapping_policy_id: str = "development-raw_envelope_batch-mapping",
) -> NormalizedRecordV1:
    binding = NormalizationInputBindingV1(
        organization_id="org-purge",
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        artifact=ARTIFACT,
        source={
            "source_id": UUID(int=10),
            "config_version_id": UUID(int=3),
            "manifest_id": UUID(int=4),
            "manifest_version": 1,
            "reference_id": UUID(int=5),
            "asset_id": "asset",
        },
        upstream_batch_checksum="a" * 64,
        input_binding_digest="b" * 64,
    )
    policy = PolicyBindingV1(
        normalization_policy_id="development-normalization",
        normalization_policy_version="1.0",
        normalization_policy_checksum="c" * 64,
        mapping_policy_id=mapping_policy_id,
        mapping_policy_version="1.0",
        mapping_policy_checksum="d" * 64,
        binding_digest="e" * 64,
    )
    return NormalizedRecordV1(
        organization_id="org-purge",
        run_id=UUID(int=20),
        step_run_id=UUID(int=30),
        output_id=f"{index + 1000:064x}",
        output_version=1,
        input_binding=binding,
        policy_binding=policy,
        completeness=Completeness.COMPLETE,
        fields=(
            _field(index, 0, "/customer_code", customer_code),
            _field(index, 5, "/address", address),
        ),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 3, tzinfo=UTC),
        output_checksum=f"{index + 5000:064x}",
        source_record_id=f"{index + 9000:064x}",
    )


CUSTOMERS_MAPPING = development_commerce_mapping_policy_id(
    "channel_customers", "RAW_ENVELOPE_BATCH"
)


def test_commerce_schema_compares_but_does_not_block_on_shared_address() -> None:
    runtime = build_entity_resolution_runtime(organization_id="org-purge")
    # 230 customer profiles share one district-level address; only two share a code.
    outputs = tuple(
        _record(
            index,
            "QH-CUST-000001" if index < 2 else f"QH-CUST-{index:06d}",
            "Hà Nội",
            CUSTOMERS_MAPPING,
        )
        for index in range(230)
    )

    result = runtime.engine.execute(outputs, "f" * 64)

    assert len(result.candidates) == 1
    assert {item.block_code for item in result.candidates[0].admitted_by} == {"EXACT_IDENTIFIER"}
    assert runtime.engine.purged_blocks == {}


class _CrowdedAddressIndex(LocalBlockingIndex):
    """Pretends one address key is already shared by more than 200 members."""

    def __init__(self, crowded_key: str) -> None:
        super().__init__()
        self.crowded_key = crowded_key

    def lookup(self, organization_id: str, digest_key: str, limit: int) -> tuple[str, ...]:
        if digest_key == self.crowded_key:
            return tuple(f"{index:064x}" for index in range(limit))
        return super().lookup(organization_id, digest_key, limit)


def test_oversized_block_is_purged_instead_of_failing_the_step() -> None:
    probe = build_entity_resolution_runtime(organization_id="org-purge")
    crowded = keyed_block_digest(
        probe.engine.block_key_provider("org-purge"), "ADDRESS_TOKEN", "Hà Nội"
    )
    runtime = build_entity_resolution_runtime(
        organization_id="org-purge", block_index=_CrowdedAddressIndex(crowded)
    )
    outputs = (
        _record(0, "QH-CUST-000001", "Hà Nội"),
        _record(1, "QH-CUST-000001", "Hà Nội"),
    )

    result = runtime.engine.execute(outputs, "f" * 64)

    assert runtime.engine.purged_blocks == {"ADDRESS_TOKEN": 2}
    assert len(result.candidates) == 1
    assert {item.block_code for item in result.candidates[0].admitted_by} == {"EXACT_IDENTIFIER"}


def test_newer_commerce_schema_version_supersedes_the_old_assignment() -> None:
    catalog = InMemoryPolicyCatalog()
    seed_development_resolution_catalog(catalog, "org-purge")
    current = catalog.resolve_runtime(
        "org-purge",
        mapping_policy_id=CUSTOMERS_MAPPING,
        mapping_policy_version="1.0",
        input_kind="RAW_ENVELOPE_BATCH",
        source_id="s",
        asset_id="a",
    ).schema
    legacy = current.model_copy(
        update={"assignment_id": "0" * 64, "canonical_schema_version": "1.1"}
    )
    catalog.register_schema_assignment("org-purge", legacy)

    resolved = catalog.resolve_runtime(
        "org-purge",
        mapping_policy_id=CUSTOMERS_MAPPING,
        mapping_policy_version="1.0",
        input_kind="RAW_ENVELOPE_BATCH",
        source_id="s",
        asset_id="a",
    ).schema

    assert resolved.canonical_schema_version == "1.2"
    address = next(item for item in resolved.field_bindings if item.role.value == "ADDRESS")
    assert address.block_code is None
