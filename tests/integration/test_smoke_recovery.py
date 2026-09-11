"""Worker-loss, retry exhaustion, deadline, and late-delivery acceptance tests."""

from __future__ import annotations

import json
import time

import pytest
from scripts.dev import (
    ProfileConfig,
    bootstrap_environment,
    collect_doctor_report,
    write_smoke_evidence,
)

from integration.smoke_support import (
    clear_smoke_queue,
    docker_enabled,
    execute_database,
    get_smoke,
    republish_smoke,
    smoke_config,
    smoke_request,
    submit_smoke,
    task_message,
    wait_for_state,
)


def _transient_exhaustion(config: ProfileConfig, run: dict[str, object]) -> dict[str, object]:
    serialized = json.dumps(task_message(run), separators=(",", ":"))
    script = "\n".join(
        (
            "import json",
            "from uuid import UUID",
            "from data_platform.bootstrap import build_runtime",
            "from data_platform.foundation.infrastructure.db.smoke_repository "
            "import SqlSmokeRepository",
            "from data_platform.foundation.workers.smoke_task import "
            "SmokeTaskHandler, TransientSmokeFailure, WorkerRetryRequested",
            f"message = json.loads({serialized!r})",
            "runtime = build_runtime()",
            "processor = lambda _: (_ for _ in ()).throw(TransientSmokeFailure())",
            "handler = SmokeTaskHandler(SqlSmokeRepository(runtime.database), "
            "runtime.clock, max_attempts=3, retention_hours=24, "
            "redelivery_after_seconds=0, processor=processor)",
            "outcome = None",
            "for _ in range(3):",
            "    try:",
            "        outcome = handler.execute(message, execution_token=UUID(message['task_id']))",
            "    except WorkerRetryRequested:",
            "        continue",
            "print(json.dumps({'status': outcome.status, 'attempt': outcome.attempt}))",
            "runtime.database.close()",
        )
    )
    completed = config.orchestrator._run(
        "run",
        "--rm",
        "--no-deps",
        "--entrypoint",
        "python",
        "api",
        "-c",
        script,
        timeout_seconds=30,
    )
    lines = [line for line in completed.stdout.splitlines() if line.startswith("{")]
    assert lines, completed.stdout
    value = json.loads(lines[-1])
    assert isinstance(value, dict)
    return value


@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_worker_kill_retry_exhaustion_deadline_and_late_delivery() -> None:
    config = smoke_config()
    try:
        bootstrap_environment(config, report=collect_doctor_report(config))
        config.orchestrator.stop(("worker",))

        crash_key = "recovery-worker-kill-0001"
        crash_response = submit_smoke(config, crash_key, smoke_request())
        assert crash_response.status_code == 202
        crash_run = crash_response.json()
        clear_smoke_queue(config)
        running_sql = (
            "UPDATE platform_core.smoke_runs SET state='running', "  # noqa: S608 - returned UUID
            f"execution_token='{crash_run['task_id']}', execution_attempt_count=1, "
            "started_at=now() - interval '31 seconds', "
            "updated_at=now() - interval '31 seconds', row_version=row_version+1 "
            f"WHERE id='{crash_run['task_id']}'"
        )
        execute_database(config, running_sql)
        config.orchestrator.start(("worker",))
        config.orchestrator._run("kill", "--signal", "SIGKILL", "worker", timeout_seconds=30)
        config.orchestrator.stop(("worker",))
        republished = republish_smoke(config, crash_run)
        assert republished["confirmed"] is True
        config.orchestrator.start(("worker",))
        recovered = wait_for_state(config, crash_run["task_id"], crash_key, {"succeeded"})
        assert recovered["execution_attempt_count"] == 2

        config.orchestrator.stop(("worker",))
        retry_key = "recovery-transient-0001"
        retry_response = submit_smoke(config, retry_key, smoke_request())
        assert retry_response.status_code == 202
        retry_run = retry_response.json()
        clear_smoke_queue(config)
        exhausted = _transient_exhaustion(config, retry_run)
        assert exhausted == {"status": "failed", "attempt": 3}
        retry_terminal = wait_for_state(config, retry_run["task_id"], retry_key, {"failed"})
        retry_error = retry_terminal["error"]
        assert isinstance(retry_error, dict)
        assert retry_error["code"] == "WORKER_RETRY_EXHAUSTED"
        assert retry_terminal["execution_attempt_count"] == 3

        deadline_key = "recovery-deadline-0001"
        deadline_response = submit_smoke(config, deadline_key, smoke_request())
        assert deadline_response.status_code == 202
        deadline_run = deadline_response.json()
        clear_smoke_queue(config)
        deadline_sql = (
            "UPDATE platform_core.smoke_runs "  # noqa: S608 - returned UUID
            "SET deadline_at=created_at + interval '1 millisecond', updated_at=now() "
            f"WHERE id='{deadline_run['task_id']}'"
        )
        execute_database(config, deadline_sql)
        timed_out_response = get_smoke(config, deadline_run["task_id"], deadline_key)
        assert timed_out_response.status_code == 200
        timed_out = timed_out_response.json()
        assert timed_out["state"] == "timed_out"
        deadline_error = timed_out["error"]
        assert isinstance(deadline_error, dict)
        assert deadline_error["code"] == "WORKER_DEADLINE_EXCEEDED"

        late_publish = republish_smoke(config, deadline_run)
        assert late_publish["confirmed"] is True
        config.orchestrator.start(("worker",))
        time.sleep(1.0)
        late = get_smoke(config, deadline_run["task_id"], deadline_key).json()
        assert late["state"] == "timed_out"
        assert late["result"] is None

        write_smoke_evidence(
            config,
            "recovery",
            {
                "worker_kill": {
                    "terminal_state": recovered["state"],
                    "execution_attempts": recovered["execution_attempt_count"],
                },
                "transient_retry_exhaustion": {
                    "terminal_state": retry_terminal["state"],
                    "execution_attempts": retry_terminal["execution_attempt_count"],
                    "error_code": retry_error["code"],
                },
                "deadline": {
                    "terminal_state": timed_out["state"],
                    "error_code": deadline_error["code"],
                },
                "late_delivery": {
                    "terminal_state": late["state"],
                    "result_written": late["result"] is not None,
                },
            },
        )
    finally:
        config.orchestrator.destroy_test_resources()
