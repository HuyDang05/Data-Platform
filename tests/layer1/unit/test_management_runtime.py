"""Focused production-orchestration tests for MongoDB management runtime."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer1 import management_runtime as runtime
from data_platform.layer1.connector_adapters.domain.technical_metadata import (
    TechnicalItem,
    TechnicalItemKind,
)
from data_platform.layer1.connector_adapters.infrastructure.wave_a import DiscoveryPage
from data_platform.layer1.validation_discovery.domain.runs import RunAggregate
from data_platform.layer1.validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
    RunState,
)


def _run() -> RunAggregate:
    now = datetime.now(UTC)
    return RunAggregate(
        uuid4(),
        RunSnapshot(
            "thesis-org",
            uuid4(),
            uuid4(),
            "a" * 64,
            AdapterSnapshot("mongodb-metadata", "1.0.0", runtime.MONGODB_ADAPTER_CHECKSUM),
            "mongodb-metadata-v1",
            ExecutionBudget(),
            now,
        ),
    )


class _Coordinator:
    def __init__(self, run: RunAggregate) -> None:
        self.run = run

    def execute(self, kind: str, run_id: Any, **kwargs: Any) -> RunAggregate:
        claimed = self.run.claim(
            owner=str(kwargs["worker_id"]),
            now=kwargs["now"],
            expires_at=self.run.snapshot.deadline,
        )
        self.run = kwargs["handler"](claimed)
        return self.run


class _Adapter:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.closed = False

    def validate(self) -> tuple[tuple[object, ...], object | None]:
        if self.fail:
            raise TimeoutError("provider unavailable")
        return (), None

    def discover(self, cursor: str | None, page_size: int) -> DiscoveryPage:
        del cursor, page_size
        return DiscoveryPage(
            (
                TechnicalItem(
                    TechnicalItemKind.COLLECTION,
                    "sales.orders",
                    "sales",
                    {"database": "sales", "collection": "orders"},
                ),
            ),
            None,
            ("listCollections:sales",),
        )

    def close(self) -> None:
        self.closed = True


def _facade(run: RunAggregate) -> runtime.MongoManagementFacade:
    value = object.__new__(runtime.MongoManagementFacade)
    value._runs = _Coordinator(run)
    return value


def test_descriptor_owner_and_safe_projection_helpers() -> None:
    reader = runtime.mongodb_descriptor_reader()
    descriptor = reader.select_for_new_config(runtime.SourceType.MONGODB, 1)
    assert descriptor is not None and descriptor.enabled

    owners = runtime._RequestOwnerDirectory("thesis-org", frozenset({"operator"}))
    assert owners.get_owner("operator") is not None
    assert owners.get_owner("unknown") is None

    run = _run().finish(RunState.SUCCEEDED, now=datetime.now(UTC))
    projection = runtime.MongoManagementFacade._run_projection("validation", run)
    assert projection["kind"] == "validate" and projection["progress"] == 100
    assert runtime.MongoManagementFacade._source_actions("POSTGRESQL", None, None) == []
    assert runtime.MongoManagementFacade._source_actions("MONGODB", None, None) == ["VALIDATE"]
    assert (
        runtime.MongoManagementFacade._safe_provider_code(TimeoutError()) == "L1-PROVIDER-TIMEOUT"
    )
    assert runtime.MongoManagementFacade._safe_provider_code(RuntimeError()) == "L1-PROVIDER-FAILED"


def test_validation_worker_succeeds_and_normalizes_timeout() -> None:
    run = _run()
    facade = _facade(run)
    adapter = _Adapter()
    facade._adapter_for = lambda _: adapter
    facade.execute_validation(run.run_id)
    assert facade._runs.run.state is RunState.SUCCEEDED
    assert adapter.closed

    failed_run = _run()
    failed = _facade(failed_run)
    failed_adapter = _Adapter(fail=True)
    failed._adapter_for = lambda _: failed_adapter
    failed.execute_validation(failed_run.run_id)
    assert failed._runs.run.state is RunState.FAILED
    assert failed._runs.run.terminal_code == "L1-PROVIDER-TIMEOUT"


def test_discovery_worker_persists_metadata_candidate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    saved: list[object] = []
    run = _run()
    facade = _facade(run)
    adapter = _Adapter()
    facade._adapter_for = lambda _: adapter
    facade._database = SimpleNamespace(
        session_factory=SimpleNamespace(begin=lambda: nullcontext(object()))
    )
    monkeypatch.setattr(
        runtime,
        "SqlArtefactRepository",
        lambda session, organization: SimpleNamespace(save_candidate=saved.append),
    )

    facade.execute_discovery(run.run_id)

    assert facade._runs.run.state is RunState.SUCCEEDED
    assert adapter.closed and len(saved) == 1
    candidate = saved[0]
    assert json.loads(candidate.structure.inline)[0]["identity"] == "sales.orders"


def test_candidate_asset_and_row_projections_are_browser_safe() -> None:
    candidate_id, source_id = uuid4(), uuid4()
    row = SimpleNamespace(
        candidate_id=candidate_id,
        source_id=source_id,
        structure={
            "inline": json.dumps(
                [
                    {
                        "kind": "COLLECTION",
                        "identity": "sales.orders",
                        "technical_metadata": {"collection": "orders"},
                        "eligibility_state": "ELIGIBLE",
                        "fact_origin": "DISCOVERED",
                    }
                ]
            )
        },
    )
    assets = runtime.MongoManagementFacade._candidate_assets(row)
    assert assets[0]["source_id"] == str(source_id)
    assert assets[0]["hierarchy"] == ["sales", "orders"]

    now = datetime.now(UTC)
    run_row = SimpleNamespace(
        run_id=uuid4(),
        source_id=source_id,
        state="RUNNING",
        terminal_code=None,
        queued_at=now,
        completed_at=None,
    )
    projection = runtime.MongoManagementFacade._row_projection("discover", run_row)
    assert projection["progress"] == 50 and projection["allowed_actions"] == ["CANCEL"]
    assert runtime.MongoManagementFacade._json_safe({"id": source_id, "items": (now,)})
