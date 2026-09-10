"""Concurrent migration lock, wait, and controlled timeout acceptance tests."""

from __future__ import annotations

import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from scripts.dev import (
    MigrationCommandFailed,
    ProfileConfig,
    collect_doctor_report,
    prepare_environment,
    write_migration_evidence,
)

from data_platform.foundation.infrastructure.db.migrations import MIGRATION_ADVISORY_LOCK_KEY


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def _lock_count(config: ProfileConfig) -> int:
    result = config.orchestrator.exec(
        "operational-db",
        (
            "psql",
            "-U",
            "platform_app",
            "-d",
            config.operational_database,
            "-Atc",
            "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND granted",
        ),
    )
    return int(result.stdout.strip())


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_concurrent_upgrade_applies_once_and_lock_timeout_is_controlled() -> None:
    config = ProfileConfig.for_profile(
        "test", run_id=str(uuid4()), api_port=_free_port(), project_root=Path.cwd()
    )
    try:
        prepare_environment(config, report=collect_doctor_report(config))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: config.orchestrator.migrate(), range(2)))

        assert sum(result["applied"] is True for result in results) == 1
        assert all(result["current_heads"] == ["f000_0001"] for result in results)

        with ThreadPoolExecutor(max_workers=1) as pool:
            holder = pool.submit(
                config.orchestrator.exec,
                "operational-db",
                (
                    "psql",
                    "-U",
                    "platform_app",
                    "-d",
                    config.operational_database,
                    "-c",
                    f"SELECT pg_advisory_lock({MIGRATION_ADVISORY_LOCK_KEY}); SELECT pg_sleep(20);",
                ),
            )
            deadline = time.monotonic() + 3
            while _lock_count(config) == 0 and time.monotonic() < deadline:
                time.sleep(0.1)
            assert _lock_count(config) == 1
            with pytest.raises(MigrationCommandFailed) as failure:
                config.orchestrator.migrate()
            holder.result(timeout=25)

        assert failure.value.code == "MIGRATION_LOCK_TIMEOUT"
        recovered = config.orchestrator.migrate()
        assert recovered["status"] == "succeeded"
        assert _lock_count(config) == 0
        write_migration_evidence(
            config,
            "concurrency",
            {
                "runs": results,
                "effective_applications": 1,
                "controlled_failure": failure.value.as_dict(),
                "recovered": recovered,
            },
        )
    finally:
        config.orchestrator.destroy_test_resources()
