"""Focused tests for the SQL persistence adapters used by Layer 1 release paths."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer1_integration.m01_source_registry.infrastructure.db import (
    query_repository as query_mod,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db import (
    source_repository as source_mod,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db import (
    artefact_repository as artefact_mod,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db import (
    unit_of_work as uow_mod,
)


class _Result:
    def __init__(self, values: list[Any]) -> None:
        self.values = values

    def scalars(self) -> list[Any]:
        return self.values

    def scalar_one_or_none(self) -> Any:
        return self.values[0] if self.values else None


class _Session:
    def __init__(self) -> None:
        self.execute_values: list[list[Any]] = []
        self.scalar_values: list[Any] = []
        self.get_values: dict[tuple[type[Any], Any], Any] = {}
        self.added: list[Any] = []
        self.merged: list[Any] = []
        self.flushes = 0
        self.commits = 0
        self.rollbacks = 0
        self.closes = 0

    def execute(self, _statement: Any) -> _Result:
        return _Result(self.execute_values.pop(0))

    def scalar(self, _statement: Any) -> Any:
        return self.scalar_values.pop(0)

    def get(self, row_type: type[Any], identifier: Any) -> Any:
        return self.get_values.get((row_type, identifier))

    def add(self, value: Any) -> None:
        self.added.append(value)

    def add_all(self, values: Any) -> None:
        self.added.extend(values)

    def merge(self, value: Any) -> None:
        self.merged.append(value)

    def flush(self) -> None:
        self.flushes += 1

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closes += 1


def test_artefact_repository_round_trips_all_durable_aggregate_types(
    monkeypatch: Any,
) -> None:
    session = _Session()
    repository = artefact_mod.SqlArtefactRepository(session, "thesis-org")
    candidate_id, source_id, reference_id = uuid4(), uuid4(), uuid4()
    candidate_row = SimpleNamespace(config_version_id=uuid4(), structure={"inline": "[]"})
    candidate = SimpleNamespace(candidate_id=candidate_id)
    reference = SimpleNamespace(
        reference_id=reference_id,
        source_id=source_id,
        config_version_id=uuid4(),
        manifest_id=uuid4(),
        capabilities=frozenset({"READ"}),
        state=SimpleNamespace(value="ACTIVE"),
        aggregate_version=2,
        issued_at=datetime.now(UTC),
        expires_at=datetime.now(UTC),
        terminal_reason=None,
    )
    monkeypatch.setattr(artefact_mod, "row_to_candidate", lambda row: ("candidate", row))
    monkeypatch.setattr(artefact_mod, "candidate_to_row", lambda value, org: (value, org))
    monkeypatch.setattr(artefact_mod, "row_to_reference", lambda row: ("reference", row))

    session.get_values[(artefact_mod.ManifestCandidateRow, candidate_id)] = candidate_row
    assert repository.candidate(candidate_id) == ("candidate", candidate_row)
    assert repository.candidate(uuid4()) is None
    repository.save_candidate(candidate)
    assert session.merged[-1] == (candidate, "thesis-org")

    session.scalar_values.extend([candidate_row, None, 4])
    assert repository.latest_candidate(source_id) == ("candidate", candidate_row)
    assert repository.current(source_id) is None
    assert repository.next_version(source_id) == 5

    now = datetime.now(UTC)
    current_row = SimpleNamespace(
        manifest_id=uuid4(),
        source_id=source_id,
        manifest_version=3,
        candidate_id=candidate_id,
        fingerprint="f" * 64,
        published_at=now,
        status="CURRENT",
        superseded_at=None,
    )
    session.scalar_values.append(current_row)
    current = repository.current(source_id)
    assert current is not None and current.current is True and current.version == 3

    unpublished = SimpleNamespace(published_at=None)
    with pytest.raises(ValueError, match="published_at"):
        repository.save_manifest(unpublished)
    manifest = SimpleNamespace(
        manifest_id=uuid4(),
        source_id=source_id,
        version=4,
        candidate_id=candidate_id,
        fingerprint="a" * 64,
        published_at=now,
        current=True,
        superseded_at=None,
    )
    del session.get_values[(artefact_mod.ManifestCandidateRow, candidate_id)]
    with pytest.raises(ValueError, match="durable candidate"):
        repository.save_manifest(manifest)
    session.get_values[(artefact_mod.ManifestCandidateRow, candidate_id)] = candidate_row
    repository.save_manifest(manifest)
    assert session.merged[-1].config_version_id == candidate_row.config_version_id

    reference_row = object()
    session.get_values[(artefact_mod.ReadReferenceRow, reference_id)] = reference_row
    assert repository.get(reference_id) == ("reference", reference_row)
    assert repository.get(uuid4()) is None
    session.scalar_values.extend([reference_row, None])
    assert repository.active(source_id) == ("reference", reference_row)
    assert repository.active(source_id) is None
    repository.save(reference)
    assert session.merged[-1].binding == {"capabilities": ["READ"]}


def test_validation_discovery_unit_of_work_commit_rollback_and_append() -> None:
    session = _Session()
    unit = uow_mod.SqlUnitOfWork(lambda: session, "thesis-org")
    with unit as active:
        assert active is unit
        active.commit()
    assert session.commits == 1 and session.rollbacks == 0 and session.closes == 1

    rollback_session = _Session()
    unit = uow_mod.SqlUnitOfWork(lambda: rollback_session)
    with unit:
        unit.rollback()
    assert rollback_session.rollbacks == 2 and rollback_session.closes == 1

    append_target = SimpleNamespace(
        values=[], append=lambda value: append_target.values.append(value)
    )
    unit.audit = append_target
    unit.append("audit", "event")
    assert append_target.values == ["event"]
    with pytest.raises(RuntimeError, match="not active"):
        unit.commit()
    unit.__exit__(None, None, None)


def test_source_query_repository_filters_pages_history_and_audit(monkeypatch: Any) -> None:
    session = _Session()
    repository = query_mod.SqlSourceQueryRepository(session)
    source_id = uuid4()
    created = datetime.now(UTC)
    cursor = query_mod._cursor(created.isoformat(), source_id)
    assert query_mod._decode_cursor(cursor) == (created, source_id)

    repository._sources = SimpleNamespace(get=lambda _org, _id: None)
    assert repository.get_projection("thesis-org", source_id) is None
    source = object()
    repository._sources = SimpleNamespace(get=lambda _org, _id: source)
    session.get_values[(query_mod.HealthProjectionRow, source_id)] = SimpleNamespace(
        observed_health="HEALTHY"
    )
    monkeypatch.setattr(
        query_mod,
        "project_source",
        lambda value, context, observed_health: (value, context.organization_id, observed_health),
    )
    assert repository.get_projection("thesis-org", source_id)[1] == "thesis-org"

    rows = [
        SimpleNamespace(source_id=uuid4(), created_at=created),
        SimpleNamespace(source_id=uuid4(), created_at=created),
    ]
    session.execute_values.append(rows)
    repository.get_projection = lambda _org, identifier: f"projection:{identifier}"  # type: ignore[method-assign]
    filters = SimpleNamespace(
        organization_id="thesis-org",
        source_type=SimpleNamespace(value="MONGODB"),
        lifecycle=SimpleNamespace(value="ACTIVE"),
        owner_id="owner-1",
        display_name="sales",
        observed_health=SimpleNamespace(value="HEALTHY"),
        cursor=cursor,
        page_size=1,
    )
    page = repository.list_sources(filters)
    assert len(page.items) == 1 and page.next_cursor is not None

    config = SimpleNamespace(
        config_version_id=uuid4(),
        version_no=1,
        status="PUBLISHED",
        source_type="MONGODB",
        endpoint={"host": "db.internal"},
        scope={"database": "sales"},
        credential_ref_id=uuid4(),
        credential_type="PASSWORD",
        tls_profile_ref=None,
        adapter_pin={"key": "mongodb"},
        canonical_hash="a" * 64,
        change_summary="initial",
        created_by="operator",
        created_at=created,
    )
    audit = SimpleNamespace(
        event_id=uuid4(),
        principal_id="operator",
        action="SOURCE_CREATED",
        result="COMMITTED",
        reason="initial",
        request_id=uuid4(),
        correlation_id=uuid4(),
        occurred_at=created,
    )
    session.execute_values.extend([[config], [audit]])
    history = repository.config_history("thesis-org", source_id)
    audits = repository.audit_history("thesis-org", source_id)
    assert history[0]["credential_ref_id"] == str(config.credential_ref_id)
    assert audits[0].action == "SOURCE_CREATED"


def test_source_repository_add_get_save_and_locked_mutation(monkeypatch: Any) -> None:
    session = _Session()
    repository = source_mod.SqlSourceRepository(session)
    source_id, config_id = uuid4(), uuid4()
    logical = SimpleNamespace(
        source_id=SimpleNamespace(value=source_id),
        versions={config_id: SimpleNamespace(config_version_id=config_id)},
    )
    monkeypatch.setattr(source_mod, "source_to_row", lambda value: SimpleNamespace(mapped=value))
    monkeypatch.setattr(source_mod, "config_to_row", lambda value: SimpleNamespace(mapped=value))
    monkeypatch.setattr(source_mod, "source_from_rows", lambda row, configs: (row, configs))

    session.execute_values.extend([[source_id], []])
    assert repository.key_exists("thesis-org", "sales") is True
    assert repository.key_exists("thesis-org", "missing") is False
    repository.add(logical)
    assert session.flushes == 1 and len(session.added) == 2

    source_row, config_row = object(), object()
    session.execute_values.extend([[source_row], [config_row], []])
    assert repository.get("thesis-org", source_id, for_update=True) == (
        source_row,
        [config_row],
    )
    assert repository.get("thesis-org", uuid4()) is None

    with pytest.raises(LookupError, match="disappeared"):
        repository.save(logical)

    existing_source = SimpleNamespace()
    existing_config = SimpleNamespace()
    session.get_values[(source_mod.SourceRow, source_id)] = existing_source
    session.get_values[(source_mod.ConfigVersionRow, config_id)] = existing_config
    updated_source = SimpleNamespace(
        **{
            name: f"updated-{name}"
            for name in (
                "display_name",
                "technical_owner_id",
                "business_owner_id",
                "lifecycle",
                "published_config_version_id",
                "row_version",
                "updated_at",
                "disabled_at",
                "archived_at",
            )
        }
    )
    updated_config = SimpleNamespace(
        **{
            name: f"updated-{name}"
            for name in (
                "status",
                "validated_at",
                "published_at",
                "superseded_at",
                "rejected_at",
                "validation_fact_id",
                "discovery_fact_id",
            )
        }
    )
    monkeypatch.setattr(source_mod, "source_to_row", lambda _value: updated_source)
    monkeypatch.setattr(source_mod, "config_to_row", lambda _value: updated_config)
    repository.save(logical)
    assert existing_source.lifecycle == "updated-lifecycle"
    assert existing_config.status == "updated-status"

    new_id = uuid4()
    logical.versions[new_id] = SimpleNamespace(config_version_id=new_id)
    repository.save(logical)
    assert updated_config in session.added
