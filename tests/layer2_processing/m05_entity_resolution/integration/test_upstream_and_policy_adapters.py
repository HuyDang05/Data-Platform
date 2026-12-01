import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    InMemoryPolicyCatalog,
    SqlResolutionPolicyCatalog,
    seed_development_resolution_catalog,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import Base
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.unit_of_work import (
    SqlResolutionUnitOfWorkFactory,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityResolutionPolicyV1


def test_policy_assignment_is_exact_and_immutable() -> None:
    catalog = InMemoryPolicyCatalog()
    policy = EntityResolutionPolicyV1(
        policy_id="p",
        policy_version="1",
        policy_checksum="a" * 64,
        blocking_version="1",
        feature_version="1",
        conflict_version="1",
        threshold_version="1",
        survivorship_version="1",
    )
    catalog.assign("org-a", "b" * 64, "customer", policy)
    assert catalog.resolve("org-a", "b" * 64, "customer") == policy
    with pytest.raises(ValueError):
        catalog.resolve("org-b", "b" * 64, "customer")
    with pytest.raises(ValueError):
        catalog.assign(
            "org-a", "b" * 64, "customer", policy.model_copy(update={"policy_version": "2"})
        )


def test_sql_policy_catalog_survives_adapter_restart() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.connect() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        Base.metadata.create_all(connection)
    factory = SqlResolutionUnitOfWorkFactory(sessionmaker(bind=engine))
    first = SqlResolutionPolicyCatalog(factory)
    seed_development_resolution_catalog(first, "org-a")

    restarted = SqlResolutionPolicyCatalog(factory)
    assert restarted.list_policies("org-a") == first.list_policies("org-a")
    assert restarted.list_assignments("org-a") == first.list_assignments("org-a")
    assert restarted.list_policies("org-b") == []


def test_development_policy_can_be_shared_without_sharing_tenant_data() -> None:
    catalog = InMemoryPolicyCatalog()
    seed_development_resolution_catalog(catalog, "*")

    resolved = catalog.resolve_runtime(
        "thesis-org",
        mapping_policy_id="development-raw_envelope_batch-mapping",
        mapping_policy_version="1.0",
        input_kind="RAW_ENVELOPE_BATCH",
        source_id="source",
        asset_id="asset",
    )

    assert resolved.schema.input_kind == "RAW_ENVELOPE_BATCH"
    assert resolved.record.state.value == "REVIEW_ONLY"
