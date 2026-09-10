"""Incompatible, multiple-head, interrupted-session, and old-volume recovery tests."""

from __future__ import annotations

import os
import socket
import time
from pathlib import Path
from typing import cast
from uuid import uuid4

import pytest
from scripts.dev import (
    MigrationCommandFailed,
    ProfileConfig,
    collect_doctor_report,
    prepare_environment,
    run_command,
    write_migration_evidence,
)

from data_platform.foundation.infrastructure.db.migrations import MIGRATION_ADVISORY_LOCK_KEY


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def _sql(config: ProfileConfig, statement: str) -> str:
    return config.orchestrator.exec(
        "operational-db",
        (
            "psql",
            "-U",
            "platform_app",
            "-d",
            config.operational_database,
            "-Atc",
            statement,
        ),
    ).stdout.strip()


def _wait_for_lock(config: ProfileConfig) -> None:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if int(_sql(config, "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND granted")):
            return
        time.sleep(0.1)
    raise AssertionError("interrupted migration session never acquired its lock")


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_incompatible_multiple_head_interruption_and_old_volume_preserve_data() -> None:
    config = ProfileConfig.for_profile(
        "test", run_id=str(uuid4()), api_port=_free_port(), project_root=Path.cwd()
    )
    try:
        prepare_environment(config, report=collect_doctor_report(config))
        config.orchestrator.migrate()
        _sql(
            config,
            "CREATE TABLE platform_core.recovery_sentinel(id integer primary key); "
            "INSERT INTO platform_core.recovery_sentinel VALUES (1)",
        )

        _sql(
            config,
            "UPDATE public.alembic_version_foundation SET version_num='f999_0001'",
        )
        incompatible = config.orchestrator.migration_status()
        with pytest.raises(MigrationCommandFailed) as incompatible_run:
            config.orchestrator.migrate()
        config.orchestrator.down()
        config.orchestrator.start_dependencies()

        assert incompatible["status"] == "incompatible"
        assert incompatible_run.value.code == "MIGRATION_INCOMPATIBLE"
        assert _sql(config, "SELECT count(*) FROM platform_core.recovery_sentinel") == "1"
        assert config.orchestrator.migration_status()["current_heads"] == ["f999_0001"]

        _sql(
            config,
            "UPDATE public.alembic_version_foundation SET version_num='f000_0001'; "
            "INSERT INTO public.alembic_version_foundation(version_num) VALUES ('f999_0001')",
        )
        multiple = config.orchestrator.migration_status()
        with pytest.raises(MigrationCommandFailed) as multiple_run:
            config.orchestrator.migrate()
        assert set(cast(list[str], multiple["current_heads"])) == {
            "f000_0001",
            "f999_0001",
        }
        assert multiple_run.value.code == "MIGRATION_INCOMPATIBLE"
        _sql(config, "DELETE FROM public.alembic_version_foundation WHERE version_num='f999_0001'")

        interruption_script = (
            "import time; from sqlalchemy import create_engine, text; "
            "from data_platform.foundation.infrastructure.configuration.settings "
            "import EnvironmentConfiguration; "
            "engine=create_engine(EnvironmentConfiguration().operational_database_url()); "
            "connection=engine.connect(); "
            f"connection.execute(text('SELECT pg_advisory_lock({MIGRATION_ADVISORY_LOCK_KEY})')); "
            "connection.commit(); time.sleep(30)"
        )
        interrupted = config.orchestrator.run_detached(
            (
                "python",
                "-c",
                interruption_script,
            )
        )
        _wait_for_lock(config)
        run_command(("docker", "stop", "--time", "1", interrupted), timeout_seconds=10)
        run_command(("docker", "rm", interrupted), timeout_seconds=10)
        recovered = config.orchestrator.migrate()

        assert recovered["status"] == "succeeded"
        assert _sql(config, "SELECT count(*) FROM platform_core.recovery_sentinel") == "1"
        assert (
            _sql(config, "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND granted")
            == "0"
        )
        write_migration_evidence(
            config,
            "recovery",
            {
                "incompatible": incompatible,
                "multiple_heads": multiple,
                "interrupted_container": "stopped",
                "old_volume_sentinel_rows": 1,
                "recovered": recovered,
            },
        )
    finally:
        config.orchestrator.destroy_test_resources()
