"""Focused production-orchestration tests for the provider-neutral management runtime."""

from __future__ import annotations

import json
from collections import deque
from contextlib import nullcontext
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer1_integration.m02_connector_adapters.domain.drive_traversal import (
    DriveFolderWorkV1,
    DriveTraversalCheckpointV1,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.technical_metadata import (
    TechnicalItem,
    TechnicalItemKind,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.provider_adapters import (
    CheckpointDiscoveryPage,
    DiscoveryPage,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.runs import RunAggregate
from data_platform.layer1_integration.m03_validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
    RunState,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.mappers import (
    row_to_run,
    run_to_row,
)
from data_platform.layer1_integration.wiring import management_runtime as runtime


def _run() -> RunAggregate:
    now = datetime.now(UTC)
    return RunAggregate(
        uuid4(),
        RunSnapshot(
            "thesis-org",
            uuid4(),
            uuid4(),
            "a" * 64,
            AdapterSnapshot(
                "mongodb-metadata",
                "1.0.0",
                runtime.MONGODB_ADAPTER_CHECKSUM,
                "mongodb",
            ),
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

    def get(self, kind: str, run_id: Any) -> RunAggregate | None:
        del kind
        return self.run if self.run.run_id == run_id else None

    def resume(self, run_id: Any, snapshot: RunSnapshot) -> RunAggregate:
        assert run_id == self.run.run_id
        self.run = self.run.resume_partial(snapshot=snapshot)
        return self.run


class _RequestCoordinator(_Coordinator):
    def __init__(self, run: RunAggregate) -> None:
        super().__init__(run)
        self.requested_kind: str | None = None

    def request(
        self,
        kind: str,
        snapshot: RunSnapshot,
        run_id: Any,
        idempotency_key: str,
    ) -> Any:
        assert idempotency_key == "validate-source-1"
        self.requested_kind = kind
        self.run = RunAggregate(run_id, snapshot)
        return run_id

    def get(self, kind: str, run_id: Any) -> RunAggregate | None:
        if kind != self.requested_kind:
            return None
        return self.run if self.run.run_id == run_id else None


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


def _facade(run: RunAggregate) -> runtime.Layer1ManagementFacade:
    value = object.__new__(runtime.Layer1ManagementFacade)
    value._runs = _Coordinator(run)
    return value


def test_create_source_persists_explicit_business_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    source_id = uuid4()

    class CapturingRegister:
        def __init__(
            self, _uow: Any, owners: Any, _vault: Any, _uuid7: Any, _descriptors: Any
        ) -> None:
            captured["owners"] = owners

        def execute(self, command: Any, _metadata: Any) -> Any:
            captured["command"] = command
            return SimpleNamespace(body={"source_id": str(source_id)})

    monkeypatch.setattr(runtime, "RegisterSource", CapturingRegister)
    facade = object.__new__(runtime.Layer1ManagementFacade)
    facade._uow_factory = object()
    facade._vault = object()
    facade._descriptors = object()
    facade._runtimes = SimpleNamespace(
        for_connector=lambda _key: SimpleNamespace(
            parse_configuration=lambda _body: SimpleNamespace()
        )
    )
    facade.source = lambda identifier, organization: {
        "source_id": identifier,
        "organization_id": organization,
    }

    result = facade.create_source(
        {
            "connector_key": "mongodb",
            "organization_id": "thesis-org",
            "requested_by": "operator",
            "roles": "PLATFORM_ADMIN",
            "technical_owner_id": "platform-team",
            "business_owner_id": "commerce-owner",
            "source_key": "orders",
            "display_name": "Orders",
            "idempotency_key": "create-orders",
        }
    )

    assert result["source_id"] == str(source_id)
    assert captured["command"].technical_owner_id.value == "platform-team"
    assert captured["command"].business_owner_id.value == "commerce-owner"
    assert captured["owners"].get_owner("platform-team") is not None
    assert captured["owners"].get_owner("commerce-owner") is not None


def test_descriptor_owner_and_safe_projection_helpers() -> None:
    reader = runtime.mongodb_descriptor_reader()
    descriptor = reader.select_for_new_config(runtime.SourceType.MONGODB, 1)
    assert descriptor is not None and descriptor.enabled

    owners = runtime._RequestOwnerDirectory("thesis-org", frozenset({"operator"}))
    assert owners.get_owner("operator") is not None
    assert owners.get_owner("unknown") is None

    run = _run().finish(RunState.SUCCEEDED, now=datetime.now(UTC))
    projection = runtime.Layer1ManagementFacade._run_projection("validation", run)
    assert projection["kind"] == "validate" and projection["progress"] == 100
    assert runtime.Layer1ManagementFacade._source_actions(True, None, None) == ["VALIDATE"]
    assert runtime.Layer1ManagementFacade._source_actions(False, None, None) == []
    assert (
        runtime.Layer1ManagementFacade._safe_provider_code(TimeoutError()) == "L1-PROVIDER-TIMEOUT"
    )
    assert (
        runtime.Layer1ManagementFacade._safe_provider_code(RuntimeError()) == "L1-PROVIDER-FAILED"
    )
    assert (
        runtime.Layer1ManagementFacade._safe_provider_code(
            ValueError("candidate structure exceeds the durable inline storage limit")
        )
        == "L1-CANDIDATE-STORAGE-LIMIT"
    )
    assert run.snapshot.connector_key == "mongodb"


def test_run_reads_are_organization_scoped_and_partial_runs_are_retryable() -> None:
    partial = _run().finish(RunState.PARTIAL, now=datetime.now(UTC), code="TRANSIENT")
    facade = _facade(partial)

    assert facade.run(str(partial.run_id), "thesis-org")["allowed_actions"] == ["RETRY"]
    with pytest.raises(LookupError, match="run was not found"):
        facade.run(str(partial.run_id), "another-org")


def test_dashboard_summary_composes_organization_scoped_operational_counts() -> None:
    now = datetime.now(UTC)
    source_id = uuid4()
    candidate = SimpleNamespace(
        source_id=source_id,
        candidate_id=uuid4(),
        organization_id="thesis-org",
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
        fingerprint="a" * 64,
        change_type="INITIAL",
        provenance={"policy_version": "mongodb-metadata-v1"},
        state="READY",
        created_at=now,
    )
    rows = deque(
        [
            [SimpleNamespace(lifecycle="ACTIVE", source_id=source_id)],
            [SimpleNamespace(state="SUCCEEDED")],
            [SimpleNamespace(state="RUNNING")],
            [candidate],
            [],
            [
                SimpleNamespace(
                    occurred_at=now,
                    action="DISCOVERY_COMPLETED",
                    source_id=source_id,
                    result="COMMITTED",
                    correlation_id=uuid4(),
                )
            ],
            [("CURRENT", 1), ("SUPERSEDED", 2)],
        ]
    )

    class Result:
        def __init__(self, values: list[Any]) -> None:
            self.values = values

        def scalars(self) -> list[Any]:
            return self.values

        def all(self) -> list[Any]:
            return self.values

    session = SimpleNamespace(execute=lambda _: Result(rows.popleft()))
    facade = object.__new__(runtime.Layer1ManagementFacade)
    facade._database = SimpleNamespace(session_factory=lambda: nullcontext(session))

    summary = facade.dashboard_summary("thesis-org")

    assert summary["source_summary"]["by_lifecycle"] == {"ACTIVE": 1}
    assert summary["run_summary"]["by_state"] == {"SUCCEEDED": 1, "RUNNING": 1}
    assert summary["asset_summary"]["by_eligibility"] == {"ELIGIBLE": 1}
    assert summary["approval_summary"]["awaiting_review"] == 1
    assert summary["manifest_summary"]["current"] == 1
    assert summary["manifest_summary"]["total"] == 3
    # Health is owned by GET /health; the read model must not invent broker/worker states.
    assert summary["platform_health"] == {
        "status": "NOT_OBSERVED",
        "source": "/health",
        "detail": "Platform health is reported by GET /health, not by this read model.",
    }
    assert summary["recent_activity"][0]["action"] == "DISCOVERY_COMPLETED"


@pytest.mark.parametrize(
    ("browser_action", "durable_kind"),
    (("validate", "validation"), ("discover", "discovery")),
)
def test_request_run_translates_browser_action_to_canonical_durable_kind(
    browser_action: str, durable_kind: str
) -> None:
    seed = _run()
    coordinator = _RequestCoordinator(seed)
    config = SimpleNamespace(
        source_type="MONGODB",
        config_version_id=seed.snapshot.config_version_id,
        canonical_hash=seed.snapshot.config_hash,
        adapter_pin={
            "key": seed.snapshot.adapter.key,
            "version": seed.snapshot.adapter.version,
            "checksum": seed.snapshot.adapter.checksum,
        },
    )
    session = SimpleNamespace(scalar=lambda _: config)
    facade = object.__new__(runtime.Layer1ManagementFacade)
    facade._database = SimpleNamespace(session_factory=lambda: nullcontext(session))
    facade._runs = coordinator
    facade._runtimes = SimpleNamespace(
        resolve_exact=lambda *_: SimpleNamespace(policy_version="mongodb-metadata-v1")
    )

    projection = facade.request_run(
        str(seed.snapshot.source_id),
        browser_action,
        {
            "organization_id": seed.snapshot.organization_id,
            "idempotency_key": "validate-source-1",
        },
    )

    assert coordinator.requested_kind == durable_kind
    assert projection["kind"] == browser_action


def test_validation_worker_succeeds_and_normalizes_timeout() -> None:
    run = _run()
    facade = _facade(run)
    adapter = _Adapter()
    binding = SimpleNamespace(cleanup=lambda value: value.close())
    facade._runtime_for = lambda _: (binding, adapter)
    facade.execute_validation(run.run_id)
    assert facade._runs.run.state is RunState.SUCCEEDED
    assert adapter.closed

    failed_run = _run()
    failed = _facade(failed_run)
    failed_adapter = _Adapter(fail=True)
    failed._runtime_for = lambda _: (binding, failed_adapter)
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
    binding = SimpleNamespace(cleanup=lambda value: value.close())
    facade._runtime_for = lambda _: (binding, adapter)
    facade._database = SimpleNamespace(
        session_factory=SimpleNamespace(begin=lambda: nullcontext(object()))
    )
    monkeypatch.setattr(
        runtime,
        "SqlArtefactRepository",
        lambda session, organization: SimpleNamespace(
            latest_candidate=lambda source_id: None, save_candidate=saved.append
        ),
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
    assets = runtime.Layer1ManagementFacade._candidate_assets(row)
    assert assets[0]["source_id"] == str(source_id)
    assert assets[0]["provenance"] == {
        "source_id": str(source_id),
        "candidate_id": str(candidate_id),
    }
    assert assets[0]["hierarchy"] == [
        {"kind": "DATABASE", "identity": "sales"},
        {"kind": "COLLECTION", "identity": "sales.orders"},
    ]

    now = datetime.now(UTC)
    run_row = SimpleNamespace(
        run_id=uuid4(),
        source_id=source_id,
        state="RUNNING",
        terminal_code=None,
        queued_at=now,
        completed_at=None,
    )
    projection = runtime.Layer1ManagementFacade._row_projection("discover", run_row)
    assert projection["progress"] == 50 and projection["allowed_actions"] == ["CANCEL"]
    assert runtime.Layer1ManagementFacade._json_safe({"id": source_id, "items": (now,)})


def test_candidate_item_has_binding_provenance_and_normalized_utc_metadata() -> None:
    run = _run()
    item = TechnicalItem(
        TechnicalItemKind.FILE,
        "gdrive://drive/file-1",
        "gdrive://drive/root",
        {
            "name": "report.pdf",
            "mime_type": "application/pdf",
            "modified_at": "2026-10-23T16:00:00+07:00",
            "created_at": None,
        },
    )
    drive_run = RunAggregate(
        run.run_id,
        RunSnapshot(
            run.snapshot.organization_id,
            run.snapshot.source_id,
            run.snapshot.config_version_id,
            run.snapshot.config_hash,
            AdapterSnapshot("google-drive-metadata", "1.0.0", "d" * 64, "google-drive"),
            "google-drive-metadata-v1",
            run.snapshot.budget,
            run.snapshot.queued_at,
        ),
    )

    value = runtime.Layer1ManagementFacade._candidate_item(drive_run, item)

    assert value["identity"] == "gdrive://drive/file-1"
    assert value["eligibility_state"] == "ELIGIBLE"
    assert value["technical_metadata"]["modified_at"] == "2026-10-23T09:00:00Z"
    assert value["technical_metadata"]["created_at"] is None
    assert value["provenance"]["config_version_id"] == str(run.snapshot.config_version_id)


@pytest.mark.parametrize("forbidden", ["content", "body", "password", "private_key", "token"])
def test_candidate_metadata_rejects_content_and_credentials(forbidden: str) -> None:
    with pytest.raises(ValueError, match="content and credential"):
        runtime.Layer1ManagementFacade._normalize_metadata({forbidden: "must-not-persist"})


def test_provider_native_hierarchy_uses_stable_identity_not_display_path() -> None:
    assert runtime.Layer1ManagementFacade._hierarchy(
        {
            "kind": "INDEX",
            "identity": "sales.orders.customer_id_1",
            "parent": "sales.orders",
            "technical_metadata": {"keys": {"customer_id": 1}},
        }
    ) == [
        {"kind": "DATABASE", "identity": "sales"},
        {"kind": "COLLECTION", "identity": "sales.orders"},
        {"kind": "INDEX", "identity": "sales.orders.customer_id_1"},
    ]
    assert runtime.Layer1ManagementFacade._hierarchy(
        {
            "kind": "FILE",
            "identity": "gdrive://file-1",
            "parent": "gdrive://folder-1",
            "technical_metadata": {
                "drive_id": "drive-1",
                "root_folder_id": "root-1",
                "path": "Quarterly report.pdf",
            },
        }
    ) == [
        {"kind": "DRIVE", "identity": "gdrive://drive-1"},
        {"kind": "ROOT", "identity": "gdrive://drive-1/root-1"},
        {"kind": "FOLDER", "identity": "gdrive://folder-1"},
        {"kind": "FILE", "identity": "gdrive://file-1"},
    ]


def test_legacy_mongodb_facade_alias_has_removal_marker() -> None:
    assert runtime.MongoManagementFacade is runtime.Layer1ManagementFacade
    assert runtime.MONGODB_FACADE_COMPATIBILITY_REMOVAL == "2.0"


def test_retry_resumes_with_the_original_exact_snapshot() -> None:
    partial = _run().finish(RunState.PARTIAL, now=datetime.now(UTC))
    facade = _facade(partial)
    original = partial.snapshot

    projected = facade.retry(str(partial.run_id))

    assert facade._runs.run.snapshot is original
    assert projected["state"] == "QUEUED"


def test_connector_identity_round_trips_inside_immutable_run_snapshot() -> None:
    original = _run()
    row = run_to_row(original)

    restored = row_to_run(row)

    assert row.adapter_snapshot["connector_key"] == "mongodb"
    assert restored.snapshot == original.snapshot


def test_checkpointed_discovery_saves_every_page_and_resumes_without_partial_candidate() -> None:
    run = _run().claim(owner="worker", now=datetime.now(UTC), expires_at=_run().snapshot.deadline)
    initial = DriveTraversalCheckpointV1(DriveFolderWorkV1("root", "root", 0), None, (), (), ())
    after_first = DriveTraversalCheckpointV1(
        DriveFolderWorkV1("root", "root", 0), "p2", (), ("root",), ("d:file-1",), 1, 1, 10
    )
    complete = DriveTraversalCheckpointV1(
        None, None, (), ("root",), ("d:file-1", "d:file-2"), 2, 2, 20
    )
    existing = [{"kind": "FILE", "identity": "gdrive://d/file-1"}]

    class Store:
        def __init__(self) -> None:
            self.saved: list[tuple[DriveTraversalCheckpointV1, list[dict[str, object]]]] = []

        def load(
            self, run_id: object
        ) -> tuple[DriveTraversalCheckpointV1, list[dict[str, object]]]:
            del run_id
            return after_first, list(existing)

        def save(self, run_id: object, checkpoint: object, items: object, now: object) -> None:
            del run_id, now
            self.saved.append((checkpoint, list(items)))

    class Adapter:
        calls = 0

        def initial_checkpoint(self) -> DriveTraversalCheckpointV1:
            return initial

        def discover_checkpoint(
            self, checkpoint: object, *, page_size: int
        ) -> CheckpointDiscoveryPage:
            assert checkpoint == after_first and page_size == 200
            self.calls += 1
            item = TechnicalItem(TechnicalItemKind.FILE, "gdrive://d/file-2", "gdrive://d/root", {})
            return CheckpointDiscoveryPage((item,), complete, ("files.list",))

    facade = _facade(run)
    facade._drive_checkpoints = Store()
    facade._save_candidate = lambda current, items, **kwargs: setattr(facade, "saved_items", items)
    result = facade._execute_checkpointed_discovery(run, Adapter())

    assert result.state is RunState.SUCCEEDED
    assert len(facade._drive_checkpoints.saved) == 1
    assert [item["identity"] for item in facade.saved_items] == [
        "gdrive://d/file-1",
        "gdrive://d/file-2",
    ]


def test_checkpointed_discovery_checks_cancellation_before_provider_call() -> None:
    run = _run().claim(owner="worker", now=datetime.now(UTC), expires_at=_run().snapshot.deadline)
    checkpoint = DriveTraversalCheckpointV1(DriveFolderWorkV1("root", "root", 0), None, (), (), ())

    class Adapter:
        def discover_checkpoint(
            self, checkpoint: object, *, page_size: int
        ) -> CheckpointDiscoveryPage:
            raise AssertionError("provider must not be called after cancellation")

    facade = _facade(run)
    facade._runs.run = run.finish(RunState.CANCELLED, now=datetime.now(UTC))
    facade._drive_checkpoints = SimpleNamespace(load=lambda _: (checkpoint, []))
    result = facade._execute_checkpointed_discovery(run, Adapter())

    assert result.state is RunState.CANCELLED


def test_checkpointed_failure_after_a_saved_page_is_partial_and_has_no_candidate() -> None:
    run = _run()
    checkpoint = DriveTraversalCheckpointV1(
        DriveFolderWorkV1("root", "root", 0), "p2", (), ("root",), (), 1, 0, 0
    )

    class Adapter:
        def discover_checkpoint(
            self, checkpoint: object, *, page_size: int
        ) -> CheckpointDiscoveryPage:
            del checkpoint, page_size
            raise TimeoutError("provider timeout")

        def close(self) -> None:
            return None

    facade = _facade(run)
    facade._drive_checkpoints = SimpleNamespace(load=lambda _: (checkpoint, []))
    facade._runtime_for = lambda _: (
        SimpleNamespace(cleanup=lambda value: value.close()),
        Adapter(),
    )
    facade._save_candidate = lambda *_: pytest.fail("partial discovery must not save a candidate")

    facade.execute_discovery(run.run_id)

    assert facade._runs.run.state is RunState.PARTIAL
    assert facade._runs.run.terminal_code == "L1-PROVIDER-TIMEOUT"
