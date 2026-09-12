"""AC-012 synthetic canary test across files, database, logs, queue, API, and result."""

from __future__ import annotations

import os
import subprocess
from uuid import uuid4

import httpx
import pytest
from scripts.dev import (
    bootstrap_environment,
    collect_doctor_report,
    ensure_runtime_secrets,
    run_command,
)

from integration.smoke_support import (
    database_lines,
    docker_enabled,
    smoke_config,
    smoke_headers,
    smoke_request,
    submit_smoke,
    wait_for_state,
)


@pytest.mark.security
@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_generated_secret_canary_never_crosses_a_public_or_persistent_surface() -> None:
    config = smoke_config()
    canary = os.environ.get("DATA_PLATFORM_FINAL_CANARY") or f"runtime-canary-{uuid4().hex}"
    try:
        ensure_runtime_secrets(config)
        (config.secret_root / "dev-token").write_text(canary, encoding="utf-8")
        bootstrap_environment(config, report=collect_doctor_report(config))
        config.orchestrator.stop(("worker",))

        response = submit_smoke(config, "canary-check-0001", smoke_request())
        assert response.status_code == 202
        run = response.json()
        queued_message = "\n".join(
            config.orchestrator.exec(
                "redis", ("redis-cli", "LRANGE", "foundation.smoke.v1", "0", "-1")
            ).stdout.splitlines()
        )
        config.orchestrator.start(("worker",))
        result = wait_for_state(config, run["task_id"], "canary-check-0001", {"succeeded"})

        invalid_headers = smoke_headers(config, "canary-error-0001")
        invalid = httpx.post(
            f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs",
            headers=invalid_headers,
            json={"schema_version": "1.0", "unknown": canary},
            timeout=6,
        )
        database_dump = "\n".join(
            database_lines(
                config, "SELECT row_to_json(value)::text FROM platform_core.smoke_runs AS value"
            )
            + database_lines(
                config, "SELECT row_to_json(value)::text FROM platform_core.audit_events AS value"
            )
        )
        logs = config.orchestrator._run(
            "logs",
            "--no-color",
            "--tail",
            "200",
            "api",
            "worker",
            "operational-db",
            "redis",
        ).stdout
        try:
            tracked = run_command(
                ("git", "grep", "-F", canary),
                cwd=config.project_root,
                timeout_seconds=15,
            ).stdout
        except subprocess.CalledProcessError as error:
            tracked = error.stdout or ""

        surfaces = {
            "tracked": tracked,
            "database": database_dump,
            "logs": logs,
            "queue": queued_message,
            "api": response.text + invalid.text,
            "result": str(result),
        }
        assert invalid.status_code == 422
        assert all(canary not in value for value in surfaces.values())
    finally:
        config.orchestrator.destroy_test_resources()
