"""Shared real-infrastructure helpers for F000 smoke acceptance tests."""

from __future__ import annotations

import json
import os
import socket
import time
from collections.abc import Mapping
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4

import httpx
from scripts.dev import ProfileConfig


def docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def smoke_config() -> ProfileConfig:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        port = int(candidate.getsockname()[1])
    return ProfileConfig.for_profile(
        "test", run_id=str(uuid4()), api_port=port, project_root=Path.cwd()
    )


def smoke_headers(config: ProfileConfig, key: str) -> dict[str, str]:
    token = (config.secret_root / "dev-token").read_text(encoding="utf-8").strip()
    return {
        "Authorization": f"Bearer {token}",
        "X-Environment-ID": config.environment_id,
        "X-Tenant-ID": config.tenant_id,
        "Idempotency-Key": key,
    }


def smoke_request(*, nonce: UUID | None = None) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "producer": "contract-test",
        "payload": {"probe": "ping", "nonce": str(nonce or uuid4())},
    }


def submit_smoke(
    config: ProfileConfig,
    key: str,
    body: Mapping[str, object],
    *,
    timeout: float = 12.0,
) -> httpx.Response:
    return httpx.post(
        f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs",
        headers=smoke_headers(config, key),
        json=dict(body),
        timeout=timeout,
    )


def get_smoke(config: ProfileConfig, task_id: str, key: str) -> httpx.Response:
    headers = smoke_headers(config, key)
    headers.pop("Idempotency-Key")
    return httpx.get(
        f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs/{task_id}",
        headers=headers,
        timeout=6.0,
    )


def wait_for_state(
    config: ProfileConfig,
    task_id: str,
    key: str,
    expected: set[str],
    *,
    timeout_seconds: float = 35.0,
) -> dict[str, object]:
    deadline = time.monotonic() + timeout_seconds
    last: dict[str, object] = {}
    while time.monotonic() < deadline:
        response = get_smoke(config, task_id, key)
        assert response.status_code == 200, response.text
        last = cast(dict[str, object], response.json())
        if last.get("state") in expected:
            return last
        time.sleep(0.25)
    raise AssertionError(f"smoke run did not reach {sorted(expected)}; last response={last}")


def database_lines(config: ProfileConfig, sql: str) -> list[str]:
    return service_database_lines(
        config,
        "operational-db",
        config.operational_database,
        "platform_app",
        sql,
    )


def service_database_lines(
    config: ProfileConfig,
    service: str,
    database: str,
    user: str,
    sql: str,
) -> list[str]:
    """Run a bounded query against one named database service."""
    result = config.orchestrator.exec(
        service,
        (
            "psql",
            "-U",
            user,
            "-d",
            database,
            "-Atc",
            sql,
        ),
    )
    return [line for line in result.stdout.splitlines() if line]


def execute_database(config: ProfileConfig, sql: str) -> None:
    database_lines(config, sql)


def clear_smoke_queue(config: ProfileConfig) -> None:
    config.orchestrator.exec("redis", ("redis-cli", "DEL", "foundation.smoke.v1"))


def task_message(run: Mapping[str, object]) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "task_id": run["task_id"],
        "idempotency_key": run["idempotency_key"],
        "payload_checksum": run["input_sha256"],
        "correlation_id": run["correlation_id"],
        "environment_id": run["environment_id"],
        "tenant_id": run["tenant_id"],
        "deadline_at": run["deadline_at"],
        "published_at": run["created_at"],
    }


def republish_smoke(config: ProfileConfig, run: Mapping[str, object]) -> dict[str, object]:
    serialized = json.dumps(task_message(run), separators=(",", ":"))
    script = (
        "import json; from uuid import UUID; "
        "from data_platform.bootstrap import build_runtime; "
        f"message=json.loads({serialized!r}); runtime=build_runtime(); "
        "outcome=runtime.publisher.publish(message, task_id=UUID(message['task_id'])); "
        "print(json.dumps({'confirmed':outcome.confirmed,'attempts':outcome.attempts})); "
        "runtime.database.close()"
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
    return cast(dict[str, object], json.loads(lines[-1]))
