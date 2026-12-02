"""Layer 3 recovers published manifests without the kick message and across a Neo4j outage.

TC-REL-006: Layer 2 runs to an M08 manifest with a worker that does not consume Layer 3 queues;
every Layer 3 message is then deleted from the broker (the kick is lost). A normal worker and
beat start: the periodic sync must discover and materialize the manifest on its own.
TC-REL-007: Neo4j is stopped before materialization; L3-M03 fails and retries, the current
pointer must not advance; after Neo4j returns the job completes and the pointer advances.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import redis
from pymongo import MongoClient
from tests.reliability.test_database_rollback import control
from tests.support.datagen import commerce
from tests.support.journeys import ApiJourney
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.reliability, pytest.mark.timeout(900)]
LAYER3_QUEUES = ("layer3.m04.v1", "layer3.materialization.v1")


def seed() -> None:
    data = commerce(count=3)
    with MongoClient(os.environ["DP_TEST_MONGODB_URL"]) as client:
        for name in ("customers", "orders", "product_listings"):
            client.dp_test_source[name].delete_many({})
            client.dp_test_source[name].insert_many([dict(item) for item in data[name]])


def publish(
    journey: ApiJourney, prefix: str, before_publication: Callable[[], None] | None = None
) -> list[str]:
    """Two Mongo sources through M02..M08; returns the root run ids (one manifest each)."""
    sources = [journey.register_and_publish_mongo(f"{prefix}-{s}") for s in "ab"]
    runs = [str(s["processing"]["run_id"]) for s in sources]
    roots = [str(s["processing"]["root_run_id"]) for s in sources]
    for run in runs:
        journey.wait_module(run, "L2-M04", seconds=240)
    for module, gate in [
        ("L2-M05", "entity-resolution"),
        ("L2-M06", "semantic-enrichment"),
        ("L2-M08", "quality-review"),
    ]:
        if module == "L2-M08" and before_publication is not None:
            before_publication()  # the manifest is published (and Layer 3 starts) right after
        runs = journey.open_gate(gate, runs)["run_ids"]
        for run in runs:
            journey.wait_module(run, module, seconds=240)
    return roots


def scopes(journey: ApiJourney, roots: list[str]) -> list[dict]:
    items = journey.request("GET", "/catalog/manifests")["items"]
    return [item for item in items if item["root_run_id"] in roots]


def advanced(item: dict) -> bool:
    head = item.get("layer3_head") or {}
    return bool(item.get("current")) and head.get("manifest_id") == item["current"]["manifest_id"]


def wait_advanced(journey: ApiJourney, roots: list[str], seconds: int) -> tuple[bool, float]:
    started = time.monotonic()
    while time.monotonic() - started < seconds:
        items = scopes(journey, roots)
        if len(items) == len(roots) and all(advanced(item) for item in items):
            return True, time.monotonic() - started
        time.sleep(1)
    return False, time.monotonic() - started


def save(name: str, value: dict) -> None:
    metrics = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    metrics.mkdir(parents=True, exist_ok=True)
    (metrics / f"{name}.json").write_text(json.dumps(value, indent=2), encoding="utf-8")


@pytest.fixture
def restore_config(system_runtime: TestRuntime) -> Iterator[TestRuntime]:
    original = system_runtime.config.read_text(encoding="utf-8")
    try:
        yield system_runtime
    finally:
        for role in ("beat", "worker", "worker-l2"):
            system_runtime.stop_process(role)
        system_runtime.config.write_text(original, encoding="utf-8")
        system_runtime.restart_api()


@pytest.mark.tc("TC-REL-006")
@pytest.mark.req("NFR-03")
def test_lost_layer3_kick_is_recovered_by_periodic_sync(restore_config: TestRuntime) -> None:
    runtime = restore_config
    seed()
    runtime.start("worker-l2")
    journey = ApiJourney(runtime)
    try:
        roots = publish(journey, "rel-006")
        assert not any(advanced(item) for item in scopes(journey, roots))
        broker = redis.Redis.from_url(os.environ["DP_TEST_REDIS_URL"])
        lost = 0
        for queue in LAYER3_QUEUES:
            for key in broker.scan_iter(match=queue + "*"):
                lost += int(broker.llen(key)) if broker.type(key) == b"list" else 0
                broker.delete(key)
        runtime.stop_process("worker-l2")
        time.sleep(3)
        assert not any(advanced(item) for item in scopes(journey, roots)), "advanced without L3"
        runtime.start("worker")
        runtime.start("beat")
        ok, seconds = wait_advanced(journey, roots, 180)
        save(
            "layer3_lost_kick",
            dict(lost_layer3_messages=lost, recovered=ok, recovery_seconds=round(seconds, 1)),
        )
        assert ok, scopes(journey, roots)
    finally:
        journey.close()


@pytest.mark.tc("TC-REL-007")
@pytest.mark.req("NFR-03")
def test_neo4j_outage_holds_the_pointer_and_recovers(restore_config: TestRuntime) -> None:
    runtime = restore_config
    seed()
    runtime.enable_graph_fixture()
    runtime.restart_api()
    journey = ApiJourney(runtime)
    neo4j_down = False
    try:
        runtime.start("worker")  # Neo4j is up: the worker composes the graph store
        runtime.start("beat")

        def stop_neo4j() -> None:
            nonlocal neo4j_down
            control("stop", "neo4j")
            neo4j_down = True

        roots = publish(journey, "rel-007", stop_neo4j)
        # Stores other than the graph can finish; the current pointer must wait for all of them.
        held, _ = wait_advanced(journey, roots, 45)
        assert not held, "current pointer advanced while Neo4j was down"
        status = journey.client.get(
            "/api/management/v1/layer3/status", headers={"X-Correlation-ID": "rel-007"}
        ).json()
        control("start", "neo4j")
        neo4j_down = False
        ok, seconds = wait_advanced(journey, roots, 300)
        save(
            "layer3_neo4j_outage",
            dict(
                held_while_down=not held,
                retryable_jobs_while_down=status.get("retryable_jobs"),
                graph_health_while_down=status.get("store_health", {}),
                recovered=ok,
                recovery_seconds_after_restart=round(seconds, 1),
            ),
        )
        assert ok, scopes(journey, roots)
    finally:
        if neo4j_down:
            control("start", "neo4j")
        journey.close()
