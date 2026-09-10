"""Real dependency failure, compatibility, timeout, and recovery tests for health."""

from __future__ import annotations

import os
import socket
import time
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from scripts.dev import (
    ProfileConfig,
    bootstrap_environment,
    collect_doctor_report,
    write_health_evidence,
)


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def _get_health(config: ProfileConfig) -> tuple[int, dict[str, object], float]:
    started = time.monotonic()
    response = httpx.get(f"http://127.0.0.1:{config.api_port}/health", timeout=6.0)
    elapsed = time.monotonic() - started
    return response.status_code, response.json(), elapsed


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_real_dependency_failures_revision_timeout_and_recovery() -> None:
    config = ProfileConfig.for_profile(
        "test",
        run_id=str(uuid4()),
        api_port=_free_port(),
        project_root=Path.cwd(),
    )
    observations: dict[str, tuple[int, dict[str, object], float]] = {}
    try:
        bootstrap_environment(config, report=collect_doctor_report(config))
        observations["healthy"] = _get_health(config)
        assert observations["healthy"][0] == 200
        assert observations["healthy"][1]["status"] == "healthy"

        config.orchestrator.stop(("redis",))
        observations["broker_down"] = _get_health(config)
        assert observations["broker_down"][0] == 503
        assert observations["broker_down"][1]["status"] == "degraded"
        assert "redis" not in str(observations["broker_down"][1]).lower()
        config.orchestrator.start_dependencies()
        observations["broker_recovered"] = _get_health(config)
        assert observations["broker_recovered"][1]["status"] == "healthy"

        config.orchestrator.stop(("operational-db",))
        observations["database_down"] = _get_health(config)
        assert observations["database_down"][0] == 503
        assert observations["database_down"][1]["status"] == "unhealthy"
        config.orchestrator.start_dependencies()
        observations["database_recovered"] = _get_health(config)
        assert observations["database_recovered"][1]["status"] == "healthy"

        config.orchestrator.exec(
            "operational-db",
            (
                "psql",
                "-U",
                "platform_app",
                "-d",
                config.operational_database,
                "-c",
                "UPDATE public.alembic_version_foundation SET version_num='f999_0001'",
            ),
        )
        observations["revision_mismatch"] = _get_health(config)
        assert observations["revision_mismatch"][0] == 503
        assert observations["revision_mismatch"][1]["status"] == "unhealthy"
        config.orchestrator.exec(
            "operational-db",
            (
                "psql",
                "-U",
                "platform_app",
                "-d",
                config.operational_database,
                "-c",
                "UPDATE public.alembic_version_foundation SET version_num='f000_0001'",
            ),
        )
        observations["revision_recovered"] = _get_health(config)
        assert observations["revision_recovered"][1]["status"] == "healthy"

        config.orchestrator.exec(
            "redis",
            ("redis-cli", "CLIENT", "PAUSE", "3000", "ALL"),
        )
        observations["broker_timeout"] = _get_health(config)
        assert observations["broker_timeout"][0] == 503
        assert observations["broker_timeout"][1]["status"] == "degraded"
        assert observations["broker_timeout"][2] < 5.0
        time.sleep(3.1)
        observations["timeout_recovered"] = _get_health(config)
        assert observations["timeout_recovered"][1]["status"] == "healthy"

        evidence = write_health_evidence(config, observations)
        assert evidence.is_file()
    finally:
        config.orchestrator.destroy_test_resources()
