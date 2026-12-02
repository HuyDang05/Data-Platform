"""TC-PERF-006: time from task submission to completion of a no-op task, empty vs 100 queued.

The production foundation smoke task does no work besides recording its result, so
``completed_at - created_at`` measures broker hand-off, worker pickup and the result write.
Both timestamps come from the platform itself (database clock), not from the test client.
"""

from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from tests.reliability.test_broker_outage import smoke_headers, wait_worker
from tests.reporting.catalog import write_csv
from tests.support.metrics import latency_ms
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.performance, pytest.mark.timeout(600)]
SEQUENTIAL = 30
BACKLOG = 100


def submit(client: httpx.Client, runtime: TestRuntime) -> tuple[str, dict]:
    headers = smoke_headers(runtime)
    response = client.post(
        "/api/v1/smoke-runs",
        headers=headers,
        json={
            "schema_version": "1.0",
            "producer": "contract-test",
            "payload": {"probe": "ping", "nonce": str(uuid4())},
        },
    )
    assert response.status_code == 202, response.text
    return response.json()["task_id"], headers


def finished(client: httpx.Client, task_id: str, headers: dict, seconds: int = 120) -> dict:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        body = client.get("/api/v1/smoke-runs/" + task_id, headers=headers).json()
        if body["state"] == "succeeded":
            return body
        assert body["state"] not in {"failed", "timed_out"}, body
        time.sleep(0.05)
    raise AssertionError("smoke task did not finish: " + task_id)


def latency(body: dict) -> float:
    created = datetime.fromisoformat(body["created_at"])
    completed = datetime.fromisoformat(body["completed_at"])
    return (completed - created).total_seconds() * 1000


@pytest.mark.tc("TC-PERF-006")
@pytest.mark.req("NFR-06")
def test_queue_latency_empty_and_with_backlog(system_runtime: TestRuntime) -> None:
    runtime = system_runtime
    runtime.start("worker")
    rows, summary = [], []
    try:
        wait_worker(runtime)
        with httpx.Client(base_url=runtime.base_url, timeout=30) as client:
            for _ in range(5):  # warm-up
                finished(client, *submit(client, runtime))
            empty = []
            for index in range(SEQUENTIAL):
                body = finished(client, *submit(client, runtime))
                empty.append(latency(body))
                rows.append(dict(scenario="empty", index=index, latency_ms=empty[-1]))
            runtime.suspend("worker")
            try:
                pending = [submit(client, runtime) for _ in range(BACKLOG)]
            finally:
                runtime.resume("worker")
            backlog = []
            for index, (task_id, headers) in enumerate(pending):
                body = finished(client, task_id, headers, seconds=300)
                backlog.append(latency(body))
                rows.append(dict(scenario="backlog-100", index=index, latency_ms=backlog[-1]))
        for name, values in (("empty", empty), ("backlog-100", backlog)):
            summary.append(dict(scenario=name, **latency_ms(values)))
    finally:
        runtime.stop_process("worker")
    metrics = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    write_csv(metrics / "queue_latency_samples.csv", rows)
    write_csv(metrics / "queue_latency.csv", summary)
    assert len(empty) == SEQUENTIAL and len(backlog) == BACKLOG
    assert all(value >= 0 for value in empty + backlog)
