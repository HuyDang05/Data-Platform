"""Composition, process shell, and safe command tests for foundation."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from scripts.dev import ProfileConfig, collect_doctor_report, compose_command, run_command

from data_platform.bootstrap import build_runtime, create_api_process
from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.queue.celery_app import (
    FOUNDATION_QUEUE,
    create_celery_app,
)
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    operational = secret_root / "operational"
    token = secret_root / "token"
    operational.write_text("operational-secret", encoding="utf-8")
    token.write_text("token-secret", encoding="utf-8")
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "development",
            "environment_id": "foundation-dev",
            "tenant_id": "synthetic-tenant",
            "compose_project": "kltn-data-platform-dev",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform",
            },
            "operational_user": "platform_app",
            "secret_root": secret_root,
            "operational_password_file": operational,
            "dev_token_file": token,
            "broker_url": "redis://redis:6379/0",
        }
    )


def _build() -> ApplicationBuild:
    return ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="a" * 40,
        built_at=datetime(2026, 9, 10, tzinfo=UTC),
        supported_migration_heads=frozenset({"f000_0001"}),
    )


@pytest.mark.unit
def test_celery_shell_is_foundation_only_json_and_resultless(tmp_path: Path) -> None:
    app = create_celery_app(_settings(tmp_path))

    assert app.conf.accept_content == ["json"]
    assert app.conf.task_serializer == "json"
    assert app.conf.task_acks_late is True
    assert app.conf.task_ignore_result is True
    assert app.conf.result_backend is None
    assert app.conf.task_default_queue == FOUNDATION_QUEUE
    assert app.conf.task_routes == {"data_platform.foundation.smoke": {"queue": FOUNDATION_QUEUE}}


@pytest.mark.unit
def test_fastapi_shell_exposes_only_foundation_routes() -> None:
    app = create_app()
    paths = set(app.openapi()["paths"])

    assert paths == {
        "/health",
        "/api/v1/smoke-runs",
        "/api/v1/smoke-runs/{task_id}",
    }


@pytest.mark.unit
def test_composition_root_wires_one_runtime_without_connecting(tmp_path: Path) -> None:
    instant = datetime(2026, 9, 10, tzinfo=UTC)
    runtime = build_runtime(
        settings=_settings(tmp_path),
        clock=FixedClock(instant),
        build=_build(),
    )
    try:
        app = create_api_process(runtime)
        assert app.state.container is runtime
        assert runtime.clock.now() == instant
        assert runtime.publisher is not None
    finally:
        runtime.database.close()


@pytest.mark.unit
def test_safe_command_dispatcher_uses_exact_project_and_no_shell(tmp_path: Path) -> None:
    config = ProfileConfig.for_profile("test", run_id="shellcheck", project_root=tmp_path)
    command = compose_command(config, "config")

    assert command[:2] == ("docker", "compose")
    assert "--project-name" in command
    assert config.compose_project in command
    with patch("scripts.dev.subprocess.run") as called:
        run_command(("git", "--version"))
    assert called.call_args.kwargs["check"] is True
    assert "shell" not in called.call_args.kwargs


@pytest.mark.unit
def test_doctor_accepts_pinned_uv_version_from_standard_version_output() -> None:
    outputs = {
        ("uv", "--version"): "uv 0.12.7 (build metadata)\n",
        ("docker", "compose", "version", "--short"): "5.5.1\n",
        ("docker", "info", "--format", "{{.ServerVersion}}"): "28.5.1\n",
    }

    with patch("scripts.dev._capture", side_effect=lambda command: outputs[tuple(command)]):
        checks = {check.name: check for check in collect_doctor_report()}

    assert checks["uv"].passed is True
    assert checks["docker-compose"].passed is True
    assert checks["docker-daemon"].passed is True
