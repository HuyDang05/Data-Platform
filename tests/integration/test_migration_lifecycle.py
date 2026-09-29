"""Blank and repeatable F000 migration lifecycle acceptance test."""

from __future__ import annotations

import os
import socket
from pathlib import Path
from uuid import uuid4

import pytest
from scripts.dev import (
    ProfileConfig,
    collect_doctor_report,
    prepare_environment,
    write_migration_evidence,
)


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _free_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def _query(config: ProfileConfig, service: str, database: str, sql: str) -> list[str]:
    result = config.orchestrator.exec(
        service,
        (
            "psql",
            "-U",
            "platform_app" if service == "operational-db" else "crm_app",
            "-d",
            database,
            "-Atc",
            sql,
        ),
    )
    return [line for line in result.stdout.splitlines() if line]


@pytest.mark.integration
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_blank_and_repeated_upgrade_has_exact_head_and_never_touches_crm() -> None:
    config = ProfileConfig.for_profile(
        "test", run_id=str(uuid4()), api_port=_free_port(), project_root=Path.cwd()
    )
    try:
        prepare_environment(config, report=collect_doctor_report(config))
        crm_before = _query(
            config,
            "crm-db",
            config.crm_database,
            "SELECT schema_name FROM information_schema.schemata ORDER BY schema_name",
        )
        assert _query(
            config,
            "operational-db",
            config.operational_database,
            "SELECT to_regclass('public.alembic_version_foundation') IS NULL",
        ) == ["t"]

        first = config.orchestrator.migrate()
        second = config.orchestrator.migrate()
        third = config.orchestrator.migrate()
        status = config.orchestrator.migration_status()

        assert first["status"] == "succeeded"
        assert first["applied"] is True
        assert second["applied"] is False
        assert third["applied"] is False
        assert status == {
            "status": "compatible",
            "current_heads": ["f000_0001"],
            "expected_heads": ["f000_0001"],
            "error_code": None,
            "migration_namespaces": {
                "foundation": "f000_0001",
                "layer1": "f007_0007",
                "layer2": "f009_0002",
            },
        }
        assert _query(
            config,
            "operational-db",
            config.operational_database,
            "SELECT version_num FROM public.alembic_version_foundation",
        ) == ["f000_0001"]
        assert (
            _query(
                config,
                "crm-db",
                config.crm_database,
                "SELECT schema_name FROM information_schema.schemata ORDER BY schema_name",
            )
            == crm_before
        )
        assert "platform_core" not in crm_before

        write_migration_evidence(
            config,
            "lifecycle",
            {"runs": [first, second, third], "status": status, "crm_unchanged": True},
            reset=True,
        )
    finally:
        config.orchestrator.destroy_test_resources()
