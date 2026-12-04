"""Celery wiring between the M04 outbox and the store route executors, and graph migrations."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from celery import Celery

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.migration_files import (
    expected_graph_head,
    load_graph_migrations,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.migrations import (
    GraphMigrationRunner,
)
from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    ROUTE_DISPATCH_EVENT,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteReferenceReceiptV1,
    RouteResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers import M04_QUEUE, ROUTE_RESULT_TASK
from data_platform.layer3_storage.wiring.workers.routes import (
    STORE_ROUTE_TASKS,
    CeleryRoutePublisher,
    StoreNotRegistered,
    celery_route_result_reporter,
    register_store_route_task,
)
from data_platform.layer3_storage.wiring.workers.tasks import LAYER3_TASK_PAYLOADS

pytestmark = pytest.mark.unit


def _route(target: str = "L3-M01") -> MaterializationRouteV1:
    return MaterializationRouteV1(
        organization_id="org-a",
        correlation_id="job",
        job_id="b" * 64,
        route_id="c" * 64,
        attempt=2,
        target_module=target,  # type: ignore[arg-type]
        group_kind="NORMALIZED_TEXT",
        producer_module="L2-M04",
        scope_key="scope-a",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum="a" * 64,
        artifact_id="text-1",
        artifact_version=1,
        artifact_checksum="d" * 64,
        reference_validation_receipt=RouteReferenceReceiptV1(
            receipt_id="e" * 64, receipt_checksum="f" * 64, reference_set_root="1" * 64
        ),
    )


@dataclass
class Run:
    status: str
    result: RouteResultV1 | None

    def as_dict(self) -> dict[str, object]:
        return {"status": self.status}


def _verified(route: MaterializationRouteV1) -> RouteResultV1:
    return RouteResultV1(
        organization_id=route.organization_id,
        route_id=route.route_id,
        store_module=route.target_module,
        attempt=route.attempt,
        state="VERIFIED",
        item_count=1,
        item_root="2" * 64,
    )


def test_publisher_targets_only_registered_store_tasks() -> None:
    celery = MagicMock()
    publisher = CeleryRoutePublisher(celery)
    payload = _route().model_dump(mode="json")
    with pytest.raises(StoreNotRegistered):  # the outbox entry stays deferred, route QUEUED
        publisher(ROUTE_DISPATCH_EVENT, payload)
    with pytest.raises(ValueError):
        publisher("other.event", payload)
    publisher.enable("L3-M01")
    publisher(ROUTE_DISPATCH_EVENT, payload)
    task = STORE_ROUTE_TASKS["L3-M01"]
    celery.send_task.assert_called_once_with(
        task.task_name, args=[payload], queue=task.queue, ignore_result=True
    )
    with pytest.raises(ValueError):
        publisher.enable("L3-M09")


def test_store_task_reports_results_and_continues_partial_runs() -> None:
    celery = Celery("t", set_as_current=False)
    reported: list[RouteResultV1] = []
    outcomes = iter(["PARTIAL", "COMPLETED"])

    def execute(route: MaterializationRouteV1) -> Any:
        status = next(outcomes)
        return Run(status, None if status == "PARTIAL" else _verified(route))

    task = register_store_route_task(celery, "L3-M01", execute, report=reported.append)
    celery.send_task = MagicMock()  # type: ignore[method-assign]
    run = celery.tasks[task.task_name].run
    raw = _route().model_dump(mode="json")

    assert run(raw)["continued"] is True
    celery.send_task.assert_called_once_with(
        task.task_name, args=[raw], queue=task.queue, ignore_result=True
    )
    assert reported == []
    assert run(raw) == {"status": "COMPLETED"}
    assert reported == [_verified(_route())]
    assert run({"bad": 1})["status"] == "REJECTED"
    assert run(_route("L3-M03").model_dump(mode="json"))["error_code"] == "L3-ROUTE-FOREIGN"
    assert LAYER3_TASK_PAYLOADS[task.task_name] == "data-platform.l3.m04.materialization-route.v1"


def test_route_results_go_to_the_m04_route_result_task() -> None:
    celery = MagicMock()
    result = _verified(_route())
    celery_route_result_reporter(celery)(result)
    celery.send_task.assert_called_once_with(
        ROUTE_RESULT_TASK, args=[result.model_dump(mode="json")], queue=M04_QUEUE,
        ignore_result=True,
    )  # fmt: skip


def test_graph_migrations_load_from_the_manifest_with_content_checksums(tmp_path: Path) -> None:
    migrations = load_graph_migrations()
    assert [item.version for item in migrations] == [
        "l3m03_0001_graph_core",
        "l3m03_0002_graph_content",
        "l3m03_0003_membership_keys",
        "l3m03_0004_relation_evidence_refs",
    ]
    assert expected_graph_head() == "l3m03_0004_relation_evidence_refs"
    assert all(item.statements and len(item.checksum) == 64 for item in migrations)
    assert all(
        statement.startswith(("CREATE CONSTRAINT", "CREATE INDEX"))
        for item in migrations[:3]
        for statement in item.statements
    )
    # The evidence backfill only fills an absent property: re-running it rewrites nothing.
    assert all(
        "IS NULL" in statement and "evidence_reference_ids" in statement
        for statement in migrations[3].statements
    )

    # CRLF and LF checkouts of the same file yield the same checksum.
    root = tmp_path / "graph"
    (root / "versions").mkdir(parents=True)
    source = Path("src/migrations/layer3/graph")
    (root / "manifest.json").write_bytes((source / "manifest.json").read_bytes())
    for item in migrations:
        text = (source / "versions" / f"{item.version}.py").read_bytes().replace(b"\r\n", b"\n")
        (root / "versions" / f"{item.version}.py").write_bytes(text.replace(b"\n", b"\r\n"))
    assert load_graph_migrations(root) == migrations


class Ledger:
    """Each ``run`` is its own auto-commit statement, as the Neo4j applier issues them."""

    def __init__(self) -> None:
        self.applied: dict[str, str] = {}
        self.statements: list[str] = []

    def run(self, query: str, **parameters: object) -> object:
        self.statements.append(query)
        if query.startswith("MATCH (m:L3M03Migration"):
            checksum = self.applied.get(str(parameters["version"]))
            return MagicMock(single=lambda: None if checksum is None else {"checksum": checksum})
        if query.startswith("CREATE (:L3M03Migration"):
            self.applied[str(parameters["version"])] = str(parameters["checksum"])
        return MagicMock(single=lambda: None)


def test_graph_migrations_apply_once_and_converge() -> None:
    migrations = load_graph_migrations()
    ledger = Ledger()
    runner = GraphMigrationRunner(migrations)
    assert runner.apply(ledger) == tuple(item.version for item in migrations)
    assert runner.apply(ledger) == ()
    assert set(ledger.applied) == {item.version for item in migrations}


def test_worker_consumes_layer3_queues_only_when_their_tasks_are_registered() -> None:
    from data_platform import bootstrap

    base = bootstrap._worker_arguments(platform="linux")
    extended = bootstrap._worker_arguments(
        platform="linux", extra_queues=(M04_QUEUE, "layer3.m01.routes.v1", M04_QUEUE)
    )
    queues = next(item for item in extended if item.startswith("--queues="))
    assert queues == next(item for item in base if item.startswith("--queues=")) + (
        f",{M04_QUEUE},layer3.m01.routes.v1"
    )


def test_migrate_layer3_skips_every_disabled_namespace(capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from data_platform import bootstrap
    from data_platform.foundation.infrastructure.configuration.settings import (
        EnvironmentConfiguration,
    )

    settings = EnvironmentConfiguration.model_construct(
        enable_layer3_catalog_runtime=False,
        enable_layer3_vector_runtime=False,
        enable_layer3_graph_runtime=False,
    )
    assert bootstrap._migrate_layer3(settings) == 0
    assert json.loads(capsys.readouterr().out) == {
        "status": "succeeded",
        "layer3_catalog": "NOT_CONFIGURED",
        "layer3_graph": "NOT_CONFIGURED",
        "layer3_vector": "NOT_CONFIGURED",
    }


def test_catalog_runtime_needs_the_exact_head() -> None:
    from sqlalchemy import create_engine

    from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
        CATALOG_HEAD,
        catalog_head,
    )

    assert CATALOG_HEAD == "l3m04_0002"
    assert catalog_head(create_engine("sqlite://")) is None  # no schema → NOT_MIGRATED


def test_bundles_publish_only_to_stores_that_accept_them() -> None:
    from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
        ROUTE_BUNDLE_EVENT,
    )
    from data_platform.layer3_storage.wiring.workers.routes import STORE_BUNDLE_TASKS

    celery = MagicMock()
    publisher = CeleryRoutePublisher(celery)
    publisher.enable("L3-M01")
    bundle = {"target_module": "L3-M01", "routes": [_route().model_dump(mode="json")]}
    with pytest.raises(StoreNotRegistered):  # deferred until the bundle task exists
        publisher(ROUTE_BUNDLE_EVENT, bundle)
    publisher.enable_bundles("L3-M01")
    publisher(ROUTE_BUNDLE_EVENT, bundle)
    task = STORE_BUNDLE_TASKS["L3-M01"]
    celery.send_task.assert_called_once_with(
        task.task_name, args=[bundle], queue=task.queue, ignore_result=True
    )
    with pytest.raises(ValueError):
        publisher.enable_bundles("L3-M03")


def test_bundle_task_reports_all_results_at_once_and_continues_partial_routes_alone() -> None:
    from data_platform.layer3_storage.wiring.workers.routes import register_store_bundle_task

    celery = Celery("t", set_as_current=False)
    reported: list[list[RouteResultV1]] = []
    first, second = _route(), _route().model_copy(update={"route_id": "9" * 64})

    def execute(routes: list[MaterializationRouteV1]) -> list[Any]:
        return [Run("COMPLETED", _verified(routes[0])), Run("PARTIAL", None)]

    task = register_store_bundle_task(celery, "L3-M01", execute, report=reported.append)
    celery.send_task = MagicMock()  # type: ignore[method-assign]
    raw = {
        "target_module": "L3-M01",
        "routes": [
            first.model_dump(mode="json"),
            second.model_dump(mode="json"),
            _route("L3-M03").model_dump(mode="json"),  # foreign: rejected, never executed
            {"bad": 1},
        ],
    }
    summary = celery.tasks[task.task_name].run(raw)
    assert summary == {"routes": 2, "statuses": {"COMPLETED": 1, "PARTIAL": 1}, "continued": 1}
    assert reported == [[_verified(first)]]
    single = STORE_ROUTE_TASKS["L3-M01"]
    celery.send_task.assert_called_once_with(
        single.task_name,
        args=[second.model_dump(mode="json")],
        queue=single.queue,
        ignore_result=True,
    )
