"""Crash and restart the real worker/API processes while a Layer 2 run is in flight.

TC-REL-001: the worker is killed (``psutil.Process.kill``, no shutdown hook) while a step is
RUNNING; the broker redelivers after the visibility timeout, the lease expires and the step
completes with its effect applied exactly once.
TC-REL-008: API, worker and beat are all killed mid-run and restarted; the periodic Layer 2
recovery brings the run to completion.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from pymongo import MongoClient
from tests.reporting.catalog import write_csv
from tests.support.datagen import commerce
from tests.support.journeys import ApiJourney
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.reliability, pytest.mark.timeout(600)]
COLLECTIONS = ("customers", "orders", "product_listings")
LEASE_SECONDS = 45


@pytest.fixture
def seeded(system_runtime: TestRuntime) -> Iterator[tuple[TestRuntime, dict]]:
    data = commerce(count=100)
    with MongoClient(os.environ["DP_TEST_MONGODB_URL"]) as client:
        for name in COLLECTIONS:
            client.dp_test_source[name].delete_many({})
            client.dp_test_source[name].insert_many([dict(item) for item in data[name]])
    # The product default lease is 15 minutes; a shorter window makes crash detection testable.
    original = system_runtime.config.read_text(encoding="utf-8")
    config = json.loads(original)
    config["layer2_step_lease_seconds"] = LEASE_SECONDS
    system_runtime.config.write_text(json.dumps(config), encoding="utf-8")
    system_runtime.restart_api()
    system_runtime.start("worker")
    system_runtime.start("beat")
    try:
        yield system_runtime, data
    finally:
        for role in ("beat", "worker"):
            system_runtime.stop_process(role)
        system_runtime.config.write_text(original, encoding="utf-8")
        system_runtime.restart_api()


def running_step(journey: ApiJourney, run_id: str, seconds: int = 120) -> dict:
    """Poll until a step is RUNNING (the moment to crash)."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        page = journey.request("GET", f"/layer2/runs/{run_id}/steps")
        journey.observe_steps(run_id, page)
        running = [s for s in page["items"] if s["state"] == "RUNNING"]
        if running:
            return running[0]
        if page["items"] and all(s["state"] in {"SUCCEEDED", "SKIPPED"} for s in page["items"]):
            break
        time.sleep(0.05)
    raise AssertionError("no step was observed RUNNING; nothing to interrupt")


def m04_counts(journey: ApiJourney, run_id: str) -> dict[str, int]:
    counts = {}
    for item in journey.request("GET", f"/layer2/runs/{run_id}/outputs")["items"]:
        if item.get("module_owner") != "L2-M04":
            continue
        name = str(item.get("asset_display_name") or "")
        collection = next((c for c in COLLECTIONS if c in name), name)
        summary = journey.request(
            "GET", f"/layer2/runs/{run_id}/outputs/{item['artifact_id']}/normalized-summary"
        )
        counts[collection] = summary["output_count"]
    return counts


def record(name: str, row: dict) -> None:
    metrics = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    metrics.mkdir(parents=True, exist_ok=True)
    path = metrics / "process_recovery.csv"
    rows = []
    if path.exists():
        import csv

        with path.open(encoding="utf-8-sig") as stream:
            rows = [r for r in csv.DictReader(stream) if r.get("tc") != name]
    write_csv(path, [*rows, {"tc": name, **row}])


def assert_once(journey: ApiJourney, run_id: str, data: dict, step: dict) -> dict:
    steps = journey.request("GET", f"/layer2/runs/{run_id}/steps")["items"]
    crashed = next(s for s in steps if s["step_run_id"] == step["step_run_id"])
    assert crashed["state"] == "SUCCEEDED", crashed
    # One effect receipt per step, and M04 holds exactly one output per source record.
    assert all(s["effect_receipt_id"] for s in steps if s["state"] == "SUCCEEDED"), steps
    counts = m04_counts(journey, run_id)
    assert counts == {c: len(data[c]) for c in COLLECTIONS}, counts
    return crashed


@pytest.mark.tc("TC-REL-001")
@pytest.mark.req("NFR-03", "NFR-04")
def test_killed_worker_step_is_redelivered_and_applied_once(seeded: tuple) -> None:
    runtime, data = seeded
    journey = ApiJourney(runtime)
    try:
        source = journey.register_and_publish_mongo("rel-001-crash")
        run_id = str(source["processing"]["run_id"])
        step = running_step(journey, run_id)
        killed_at = time.monotonic()
        runtime.stop_process("worker", flush=False)
        time.sleep(2)
        runtime.start("worker")
        journey.wait_module(run_id, "L2-M04", seconds=240)
        recovered = time.monotonic() - killed_at
        crashed = assert_once(journey, run_id, data, step)
        assert crashed["attempt"] >= step["attempt"], (step, crashed)
        record(
            "TC-REL-001",
            dict(
                interrupted_module=step["module_owner"],
                attempt_before=step["attempt"],
                attempt_after=crashed["attempt"],
                fencing_before=step["fencing_token"],
                fencing_after=crashed["fencing_token"],
                recovery_seconds=round(recovered, 1),
                outputs=json.dumps(m04_counts(journey, run_id)),
            ),
        )
    finally:
        journey.close()


@pytest.mark.tc("TC-REL-008")
@pytest.mark.req("NFR-03")
def test_full_restart_mid_run_resumes_to_completion(seeded: tuple) -> None:
    runtime, data = seeded
    journey = ApiJourney(runtime)
    try:
        source = journey.register_and_publish_mongo("rel-008-restart")
        run_id = str(source["processing"]["run_id"])
        step = running_step(journey, run_id)
        killed_at = time.monotonic()
        for role in ("beat", "worker", "api"):
            runtime.stop_process(role, flush=False)
        time.sleep(2)
        runtime.start("api")
        runtime.wait_api()
        runtime.start("worker")
        runtime.start("beat")
        journey.client.close()
        journey = ApiJourney(runtime)
        journey.wait_module(run_id, "L2-M04", seconds=240)
        recovered = time.monotonic() - killed_at
        crashed = assert_once(journey, run_id, data, step)
        run = journey.request("GET", f"/layer2/runs/{run_id}")
        assert run["state"] not in {"FAILED", "CANCELLED", "EXPIRED"}, run
        record(
            "TC-REL-008",
            dict(
                interrupted_module=step["module_owner"],
                attempt_before=step["attempt"],
                attempt_after=crashed["attempt"],
                fencing_before=step["fencing_token"],
                fencing_after=crashed["fencing_token"],
                recovery_seconds=round(recovered, 1),
                outputs=json.dumps(m04_counts(journey, run_id)),
            ),
        )
    finally:
        journey.close()
