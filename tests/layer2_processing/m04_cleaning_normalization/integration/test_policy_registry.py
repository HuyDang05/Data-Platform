from datetime import UTC, datetime

from sqlalchemy import create_engine, insert
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
    CANONICAL_SCHEMAS,
    POLICY_ASSIGNMENTS,
    POLICY_HISTORY,
    POLICY_VERSIONS,
    SCHEMA_BASELINE_CANDIDATES,
    SCHEMA_BASELINES,
    VALIDATION_OBSERVATIONS,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.policy_registry import (
    SqlPolicyRegistry,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.policy_catalog import (
    build_development_policy_catalog,
)


def test_sql_registry_draft_activation_immutable_history_and_exact_assignment() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        for table in (
            POLICY_VERSIONS,
            POLICY_ASSIGNMENTS,
            POLICY_HISTORY,
            CANONICAL_SCHEMAS,
        ):
            table.create(connection)
    registry = SqlPolicyRegistry(lambda: Session(engine))
    seeded = build_development_policy_catalog("org").resolve(
        "org", "default-processing-policy", "1.0", "source", "asset", "RAW_ENVELOPE_COLLECTION"
    )
    import pytest

    with pytest.raises(ValueError, match="CHECKSUM-MISMATCH"):
        registry.create_draft(
            "org",
            "NORMALIZATION",
            seeded.normalization.model_copy(update={"policy_checksum": "f" * 64}),
            created_by="operator",
            change_reason="tampered",
        )
    registry.create_draft(
        "org",
        "NORMALIZATION",
        seeded.normalization,
        created_by="operator",
        change_reason="initial seed",
    )
    registry.create_draft(
        "org",
        "MAPPING",
        seeded.mapping,
        created_by="operator",
        change_reason="initial seed",
    )
    registry.activate(
        "org", "NORMALIZATION", seeded.normalization.policy_id, seeded.normalization.policy_version
    )
    registry.activate("org", "MAPPING", seeded.mapping.policy_id, seeded.mapping.policy_version)
    registry.assign(
        "org",
        workflow_policy_id="default-processing-policy",
        workflow_policy_version="1.0",
        source_id="source",
        asset_id="asset",
        input_kind="RAW_ENVELOPE_COLLECTION",
        normalization_policy_id=seeded.normalization.policy_id,
        normalization_policy_version=seeded.normalization.policy_version,
        mapping_policy_id=seeded.mapping.policy_id,
        mapping_policy_version=seeded.mapping.policy_version,
    )

    resolved = registry.resolve(
        "org", "default-processing-policy", "1.0", "source", "asset", "RAW_ENVELOPE_COLLECTION"
    )
    assert resolved == seeded
    with Session(engine) as session:
        schema = session.execute(CANONICAL_SCHEMAS.select()).mappings().one()
        assert schema["state"] == "ACTIVE"

    with pytest.raises(ValueError, match="IMMUTABLE"):
        registry.create_draft(
            "org",
            "MAPPING",
            seeded.mapping,
            created_by="operator",
            change_reason="illegal mutation",
        )


def test_accept_baseline_materializes_active_baseline_and_preserves_candidate_history() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        SCHEMA_BASELINE_CANDIDATES.create(connection)
        SCHEMA_BASELINES.create(connection)
        connection.execute(
            insert(SCHEMA_BASELINE_CANDIDATES).values(
                organization_id="org",
                identity="candidate-1",
                state="CANDIDATE",
                checksum="a" * 64,
                revision=0,
                created_at=datetime.now(UTC),
                safe_payload=b'{"fields":[]}',
            )
        )
    registry = SqlPolicyRegistry(lambda: Session(engine))

    registry.decide_baseline("org", "candidate-1", "accept")

    items = registry.list_baselines("org")
    assert {item["state"] for item in items} == {"ACTIVE", "ACCEPTED"}
    assert {item["candidate"] for item in items} == {False, True}


def test_schema_observation_creates_reviewable_drift_and_never_auto_promotes() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        for table in (
            SCHEMA_BASELINE_CANDIDATES,
            SCHEMA_BASELINES,
            VALIDATION_OBSERVATIONS,
        ):
            table.create(connection)
    registry = SqlPolicyRegistry(lambda: Session(engine))

    candidate_id = registry.record_schema_observation(
        "org", "run-1", "source", "asset", ({"/name": "STRING"},)
    )

    assert candidate_id is not None
    assert registry.list_baselines("org")[0]["state"] == "CANDIDATE"
    observations, cursor = registry.list_observations("org")
    assert cursor is None
    assert observations[0]["code"] == "FIELD_ADDED"
    assert observations[0]["run_id"] == "run-1"
    assert observations[0]["source_id"] == "source"
    assert observations[0]["asset_id"] == "asset"
    registry.decide_baseline("org", candidate_id, "accept")
    assert (
        registry.record_schema_observation(
            "org", "run-2", "source", "asset", ({"/name": "STRING"},)
        )
        is None
    )


def test_observations_are_bounded_filterable_and_deleted_by_run_lineage() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        for table in (
            SCHEMA_BASELINE_CANDIDATES,
            SCHEMA_BASELINES,
            VALIDATION_OBSERVATIONS,
        ):
            table.create(connection)
    registry = SqlPolicyRegistry(lambda: Session(engine))
    records = ({"/name": "STRING", "/age": "INTEGER"},)

    registry.record_schema_observation("org", "run-1", "source-1", "asset-1", records)
    registry.record_schema_observation("org", "run-2", "source-1", "asset-1", records)

    first, cursor = registry.list_observations("org", limit=1, run_id="run-1")
    assert len(first) == 1
    assert cursor is not None
    second, next_cursor = registry.list_observations(
        "org", cursor=cursor, limit=1, run_id="run-1", severity="WARNING"
    )
    assert len(second) == 1
    assert next_cursor is None
    assert registry.delete_observations("org", ("run-1",)) == 2
    remaining, _ = registry.list_observations("org")
    assert {item["run_id"] for item in remaining} == {"run-2"}
