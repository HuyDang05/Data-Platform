from datetime import UTC, datetime
from uuid import UUID

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    NormalizationSession,
    SessionState,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    InMemoryNormalizationStore,
    SqlNormalizationStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
    OUTPUTS,
    VALIDATION_OBSERVATIONS,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    NormalizationEvidence,
    OutputVersionReceipt,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    ObservationCode,
    ObservationSeverity,
    ValidationObservationV1,
)


def test_semantic_effect_is_unique_and_session_updates_use_cas() -> None:
    store = InMemoryNormalizationStore()
    session = NormalizationSession(
        "org",
        UUID(int=1),
        "a" * 64,
        SessionState.RECEIVED,
        1,
        0,
        datetime(2027, 1, 1, tzinfo=UTC),
    )
    store.add_session(session)
    with pytest.raises(ValueError, match="semantic effect"):
        store.add_session(session)
    advanced = session.transition(SessionState.RESOLVING_INPUT, fence=1)
    store.save_session(advanced, expected_revision=0)
    with pytest.raises(ValueError, match="stale"):
        store.save_session(advanced, expected_revision=0)


def test_sql_observation_evidence_persists_mandatory_lineage_columns() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        VALIDATION_OBSERVATIONS.create(connection)
    observation = ValidationObservationV1(
        observation_id="1" * 64,
        code=ObservationCode.INVALID_FORMAT,
        severity=ObservationSeverity.ERROR,
        review_required=True,
        source_path="/email",
        expected_type="EMAIL",
        observed_type="TEXT",
        evidence_checksum="2" * 64,
        observation_checksum="3" * 64,
    )
    run_id = UUID(int=10)
    with Session(engine) as session, session.begin():
        SqlNormalizationStore(session).put_evidence(
            NormalizationEvidence(
                organization_id="org",
                session_id=UUID(int=11),
                run_id=run_id,
                source_id="source-1",
                asset_id="asset-1",
                observations=(observation,),
            )
        )
    with Session(engine) as session:
        row = session.execute(select(VALIDATION_OBSERVATIONS)).mappings().one()
    assert row["run_id"] == str(run_id)
    assert row["source_id"] == "source-1"
    assert row["asset_id"] == "asset-1"
    assert row["severity"] == "ERROR"


def test_sql_output_version_resolution_uses_denormalized_lineage_lookup() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        OUTPUTS.create(connection)
    selected = OutputVersionReceipt(
        organization_id="org",
        lineage_key="a" * 64,
        output_id="b" * 64,
        output_version=1,
        policy_binding_digest="c" * 64,
        output_checksum="d" * 64,
    )
    unrelated = OutputVersionReceipt(
        organization_id="org",
        lineage_key="e" * 64,
        output_id="f" * 64,
        output_version=1,
        policy_binding_digest="c" * 64,
        output_checksum="0" * 64,
    )
    with Session(engine) as session, session.begin():
        store = SqlNormalizationStore(session)
        store.put_output_versions((selected, unrelated))
    with Session(engine) as session:
        result = SqlNormalizationStore(session).resolve_output_version(
            "org", selected.lineage_key, selected.policy_binding_digest
        )
    assert result == (1, None)


def test_sql_duplicate_members_fit_the_bounded_identity_column() -> None:
    from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
        DUPLICATE_GROUPS,
        DUPLICATE_MEMBERS,
    )
    from data_platform.layer2_processing.m04_cleaning_normalization.ports.persistence import (
        DuplicateEvidence,
    )

    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.begin() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        DUPLICATE_GROUPS.create(connection)
        DUPLICATE_MEMBERS.create(connection)
    group = DuplicateEvidence(group_id="a" * 64, member_ids=("b" * 64, "c" * 64))
    evidence = NormalizationEvidence(
        organization_id="org",
        session_id=UUID(int=11),
        run_id=UUID(int=10),
        source_id="source-1",
        asset_id="asset-1",
        duplicate_groups=(group,),
    )
    for _ in range(2):  # replaying the same evidence is idempotent
        with Session(engine) as session, session.begin():
            SqlNormalizationStore(session).put_evidence(evidence)
    with Session(engine) as session:
        rows = session.execute(select(DUPLICATE_MEMBERS)).mappings().all()
    limit = DUPLICATE_MEMBERS.c.identity.type.length
    assert len(rows) == 2
    assert all(len(row["identity"]) <= limit for row in rows)
    assert {bytes(row["safe_payload"]).decode() for row in rows} == {
        f"{'a' * 64}:{'b' * 64}",
        f"{'a' * 64}:{'c' * 64}",
    }
