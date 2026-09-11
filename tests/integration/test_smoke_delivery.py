"""Happy-path and dependency-outage smoke delivery acceptance tests."""

from __future__ import annotations

import time

import pytest
from scripts.dev import bootstrap_environment, collect_doctor_report, write_smoke_evidence

from integration.smoke_support import (
    docker_enabled,
    smoke_config,
    smoke_request,
    submit_smoke,
    wait_for_state,
)


@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_happy_path_worker_restore_and_publish_unconfirmed_recovery() -> None:
    config = smoke_config()
    observations: dict[str, object] = {}
    try:
        bootstrap_environment(config, report=collect_doctor_report(config))

        happy_body = smoke_request()
        happy = submit_smoke(config, "delivery-happy-0001", happy_body)
        if happy.status_code != 202:
            config.orchestrator.logs(("api", "worker"))
        assert happy.status_code == 202
        happy_run = happy.json()
        happy_terminal = wait_for_state(
            config, happy_run["task_id"], "delivery-happy-0001", {"succeeded"}
        )
        assert happy_terminal["result"] == {
            "probe": "pong",
            "input_sha256": happy_terminal["input_sha256"],
        }
        observations["happy_path"] = {
            "states": [happy_run["state"], happy_terminal["state"]],
            "execution_attempts": happy_terminal["execution_attempt_count"],
        }

        config.orchestrator.stop(("worker",))
        held = submit_smoke(config, "delivery-worker-down-0001", smoke_request())
        assert held.status_code == 202
        held_run = held.json()
        assert held_run["state"] == "queued"
        config.orchestrator.start(("worker",))
        restored = wait_for_state(
            config, held_run["task_id"], "delivery-worker-down-0001", {"succeeded"}
        )
        observations["worker_restore"] = {
            "states": [held_run["state"], restored["state"]],
            "execution_attempts": restored["execution_attempt_count"],
        }

        config.orchestrator.stop(("redis",))
        started = time.monotonic()
        unconfirmed_body = smoke_request()
        unavailable = submit_smoke(
            config,
            "delivery-unconfirmed-0001",
            unconfirmed_body,
            timeout=15.0,
        )
        publish_elapsed = time.monotonic() - started
        assert unavailable.status_code == 503, unavailable.text
        error = unavailable.json()
        assert error["code"] == "PUBLISH_UNCONFIRMED"
        task_id = error["details"]["task_id"]
        assert publish_elapsed < 5.0
        config.orchestrator.start_dependencies()
        recovered_submit = submit_smoke(
            config,
            "delivery-unconfirmed-0001",
            unconfirmed_body,
        )
        assert recovered_submit.status_code == 200
        recovered = wait_for_state(config, task_id, "delivery-unconfirmed-0001", {"succeeded"})
        observations["publish_recovery"] = {
            "initial_status": unavailable.status_code,
            "error_code": error["code"],
            "publish_elapsed_seconds": round(publish_elapsed, 3),
            "recovery_status": recovered_submit.status_code,
            "terminal_state": recovered["state"],
            "dispatch_attempts": recovered["dispatch_attempt_count"],
        }
        evidence = write_smoke_evidence(
            config,
            "delivery",
            observations,
            reset=True,
        )
        assert evidence.is_file()
    finally:
        config.orchestrator.destroy_test_resources()
