import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m05_entity_resolution.domain import allocate_entity, snapshot
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import Base
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.repositories import (
    InMemoryResolutionStore,
    SqlResolutionStore,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    ConflictAssessmentV1,
    ConflictSeverity,
    EntityType,
)


def test_append_only_tenant_isolation_and_head_cas() -> None:
    store = InMemoryResolutionStore()
    store.append("members", "org-a", "m", {"checksum": "a"})
    store.append("members", "org-a", "m", {"checksum": "a"})
    assert store.get("members", "org-b", "m") is None
    with pytest.raises(ValueError):
        store.append("members", "org-a", "m", {"checksum": "b"})
    entity_id = allocate_entity("org-a", "m", EntityType.CUSTOMER)
    head = snapshot(entity_id, EntityType.CUSTOMER, ("m",))
    store.compare_and_swap("org-a", entity_id, None, head)
    with pytest.raises(ValueError):
        store.compare_and_swap("org-a", entity_id, None, head)


def test_sql_append_replay_compares_canonical_payload_not_python_container_type() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.connect() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        Base.metadata.create_all(connection)
        conflict = ConflictAssessmentV1(
            conflict_code="TRUSTED_IDENTIFIER_CONFLICT",
            severity=ConflictSeverity.FATAL,
            rule_version="conflicts-1",
            evidence_root="a" * 64,
        )
        with Session(bind=connection) as session:
            store = SqlResolutionStore(session)
            store.append("conflicts", "org-a", "conflict-root", (conflict,))
            session.commit()
        with Session(bind=connection) as replay_session:
            replay = SqlResolutionStore(replay_session)
            replay.append("conflicts", "org-a", "conflict-root", (conflict,))
            replay_session.commit()
