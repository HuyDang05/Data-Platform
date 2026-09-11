"""Concurrent and broker-duplicate idempotency acceptance tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from scripts.dev import bootstrap_environment, collect_doctor_report, write_smoke_evidence

from integration.smoke_support import (
    database_lines,
    docker_enabled,
    republish_smoke,
    smoke_config,
    smoke_request,
    submit_smoke,
    wait_for_state,
)


@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_concurrent_and_broker_duplicates_have_one_effective_result() -> None:
    config = smoke_config()
    key = "idempotency-concurrent-0001"
    body = smoke_request()
    try:
        bootstrap_environment(config, report=collect_doctor_report(config))
        config.orchestrator.stop(("worker",))
        with ThreadPoolExecutor(max_workers=5) as pool:
            responses = list(pool.map(lambda _: submit_smoke(config, key, body), range(5)))
        assert sorted(response.status_code for response in responses) == [200, 200, 200, 200, 202]
        runs = [response.json() for response in responses]
        assert len({run["task_id"] for run in runs}) == 1
        run = runs[0]

        conflict = submit_smoke(config, key, smoke_request())
        assert conflict.status_code == 409
        assert conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"

        duplicate_one = republish_smoke(config, run)
        duplicate_two = republish_smoke(config, run)
        assert duplicate_one["confirmed"] is True
        assert duplicate_two["confirmed"] is True
        config.orchestrator.start(("worker",))
        try:
            terminal = wait_for_state(config, run["task_id"], key, {"succeeded"})
        except AssertionError:
            config.orchestrator.logs(("worker",))
            raise
        assert terminal["execution_attempt_count"] == 1
        assert database_lines(
            config,
            f"SELECT count(*) FROM platform_core.smoke_runs WHERE idempotency_key='{key}'",  # noqa: S608 - generated test key
        ) == ["1"]
        result_count_sql = (
            "SELECT count(*) FROM platform_core.smoke_runs "  # noqa: S608 - returned UUID
            f"WHERE id='{run['task_id']}' AND state='succeeded' "
            "AND result_payload IS NOT NULL"
        )
        assert database_lines(config, result_count_sql) == ["1"]
        write_smoke_evidence(
            config,
            "idempotency",
            {
                "concurrent_requests": 5,
                "durable_rows": 1,
                "broker_duplicate_messages": 2,
                "conflict_status": conflict.status_code,
                "terminal_state": terminal["state"],
                "effective_results": 1,
                "execution_attempts": terminal["execution_attempt_count"],
            },
        )
    finally:
        config.orchestrator.destroy_test_resources()
