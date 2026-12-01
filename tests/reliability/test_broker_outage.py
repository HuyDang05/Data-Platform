"""Actual broker outage with a queued production smoke task and a reconnecting worker."""

import os
import time
from pathlib import Path
from uuid import uuid4

import httpx
import psutil
import pytest
from tests.reliability.test_database_rollback import control
from tests.reporting.catalog import write_csv
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.reliability, pytest.mark.timeout(240)]


def smoke_headers(runtime: TestRuntime) -> dict[str, str]:
    assert runtime.settings is not None
    return {
        "Authorization": "Bearer "
        + runtime.settings.dev_token_file.read_text(encoding="utf-8").strip(),
        "X-Environment-ID": "dp-test-runtime",
        "X-Tenant-ID": "dp-test-org",
        "Idempotency-Key": uuid4().hex,
    }


def wait_worker(runtime: TestRuntime, seconds: int = 45) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        assert runtime.processes["worker"].poll() is None
        if "ready." in (runtime.root / "worker.log").read_text(encoding="utf-8", errors="replace"):
            return
        time.sleep(0.2)
    raise AssertionError("Celery test worker did not become ready")


@pytest.mark.tc("TC-REL-002")
@pytest.mark.req("NFR-03", "NFR-07")
def test_redis_sixty_second_outage_preserves_queued_task_and_api_process(
    system_runtime: TestRuntime,
) -> None:
    runtime = system_runtime
    runtime.start("worker")
    wait_worker(runtime)
    process = psutil.Process(runtime.processes["worker"].pid)
    headers = smoke_headers(runtime)
    process.suspend()  # Hold consumption while placing a task in the real broker.
    suspended = True
    restored = False
    try:
        response = httpx.post(
            runtime.base_url + "/api/v1/smoke-runs",
            headers=headers,
            json={
                "schema_version": "1.0",
                "producer": "contract-test",
                "payload": {"probe": "ping", "nonce": str(uuid4())},
            },
            timeout=10,
        )
        assert response.status_code == 202, response.text
        task_id = response.json()["task_id"]
        control("stop", "redis")
        process.resume()
        suspended = False
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            assert runtime.processes["worker"].poll() is None
            assert runtime.processes["api"].poll() is None
            time.sleep(0.5)
        health = httpx.get(runtime.base_url + "/health", timeout=10)
        assert health.status_code == 503, health.text
        control("start", "redis")
        restored = True
        recovery_started = time.perf_counter()
        deadline = time.monotonic() + 60
        result = {}
        while time.monotonic() < deadline:
            response = httpx.get(
                runtime.base_url + "/api/v1/smoke-runs/" + task_id, headers=headers, timeout=10
            )
            assert response.status_code == 200, response.text
            result = response.json()
            if result["state"] == "succeeded":
                break
            assert result["state"] not in {"failed", "timed_out"}, result
            time.sleep(0.2)
        assert result["state"] == "succeeded", result
        assert result["execution_attempt_count"] == 1
        write_csv(
            Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual"))
            / "metrics/broker_recovery.csv",
            [
                dict(
                    tc="TC-REL-002",
                    status="PASS",
                    outage_seconds=60,
                    recovery_seconds=time.perf_counter() - recovery_started,
                    lost_tasks=0,
                    duplicates=0,
                    scope="production foundation smoke task",
                )
            ],
        )
    finally:
        if suspended:
            process.resume()
        if not restored:
            control("start", "redis")
        runtime.stop_process("worker")
