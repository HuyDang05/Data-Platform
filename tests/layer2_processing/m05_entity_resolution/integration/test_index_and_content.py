import hashlib

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from data_platform.layer2_processing.m05_entity_resolution.composition import (
    build_entity_resolution_runtime,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    LocalBlockingIndex,
    LocalContentStore,
    SqlBlockingIndex,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import Base


def test_tenant_index_content_checksum_and_production_gate() -> None:
    index = LocalBlockingIndex()
    index.add("org-a", "digest", "m2")
    index.add("org-a", "digest", "m1")
    assert index.lookup("org-a", "digest", 10) == ("m1", "m2")
    assert index.lookup("org-b", "digest", 10) == ()
    store = LocalContentStore()
    payload = b"sensitive staged only"
    checksum = hashlib.sha256(payload).hexdigest()
    store.stage("org-a", checksum, payload)
    assert store.read("org-a", checksum) == payload and store.seal("org-a", checksum) == checksum
    with pytest.raises(ValueError):
        build_entity_resolution_runtime(environment="production")


def test_sql_blocking_index_survives_adapter_restart_and_supersedes_members() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.connect() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        Base.metadata.create_all(connection)
    sessions = sessionmaker(bind=engine)
    first = SqlBlockingIndex(sessions)
    first.add(
        "org-a",
        "a" * 64,
        "member-a",
        block_code="EXACT_IDENTIFIER",
        block_version="1.0",
        evidence_root="b" * 64,
    )
    first.add(
        "org-a",
        "a" * 64,
        "member-b",
        block_code="EXACT_IDENTIFIER",
        block_version="1.0",
        evidence_root="c" * 64,
    )

    restarted = SqlBlockingIndex(sessions)
    assert restarted.lookup("org-a", "a" * 64, 10) == ("member-a", "member-b")
    assert restarted.impacted("org-a", "member-a", 10) == ("member-b",)
    assert restarted.lookup("org-b", "a" * 64, 10) == ()
    restarted.supersede("org-a", "member-a")
    assert restarted.lookup("org-a", "a" * 64, 10) == ("member-b",)


def _sqlite_index() -> SqlBlockingIndex:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.connect() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
        Base.metadata.create_all(connection)
    return SqlBlockingIndex(sessionmaker(bind=engine))


def test_sql_blocking_index_page_batches_match_single_member_operations() -> None:
    index = _sqlite_index()
    rows = [
        ("a" * 64, f"member-{position:02d}", "EXACT_IDENTIFIER", "1.0", "b" * 64)
        for position in range(5)
    ] + [("c" * 64, "member-00", "NORMALIZED_PHONE", "1.0", "d" * 64)]
    index.add_many("org-a", rows)
    index.add_many("org-a", rows)  # idempotent upsert

    found = index.lookup_many("org-a", ["a" * 64, "c" * 64, "e" * 64], 3)

    assert found == {
        "a" * 64: ("member-00", "member-01", "member-02"),
        "c" * 64: ("member-00",),
        "e" * 64: (),
    }
    assert found["a" * 64] == index.lookup("org-a", "a" * 64, 3)
    assert index.lookup_many("org-b", ["a" * 64], 3) == {"a" * 64: ()}
    index.supersede_many("org-a", ["member-00", "member-01"])
    assert index.lookup_many("org-a", ["a" * 64, "c" * 64], 10) == {
        "a" * 64: ("member-02", "member-03", "member-04"),
        "c" * 64: (),
    }
    # A superseded member re-admitted by a later version becomes active again.
    index.add_many("org-a", rows[:1])
    assert index.lookup("org-a", "a" * 64, 1) == ("member-00",)
