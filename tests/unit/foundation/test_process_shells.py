"""Composition, process shell, and safe command tests for the foundation phase."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from scripts.dev import compose_command, run_command

from data_platform.bootstrap import build_runtime, create_api_process
from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.queue.celery_app import (
    FOUNDATION_QUEUE,
    LAYER2_INTAKE_QUEUE,
    LAYER2_STRUCTURED_QUEUE,
    create_celery_app,
)
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock


def _settings(tmp_path: Path) -> EnvironmentConfiguration:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    secret_paths: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        path = secret_root / name
        path.write_text(f"{name}-secret", encoding="utf-8")
        secret_paths[name] = path
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "development",
            "environment_id": "f000-dev",
            "tenant_id": "synthetic-tenant",
            "compose_project": "kltn-data-platform-dev",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform",
            },
            "crm_identity": {"host": "crm-db", "port": 5432, "database": "crm_demo"},
            "operational_user": "platform_app",
            "crm_user": "crm_app",
            "secret_root": secret_root,
            "operational_password_file": secret_paths["operational"],
            "crm_password_file": secret_paths["crm"],
            "dev_token_file": secret_paths["token"],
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
def test_celery_shell_is_json_only_bounded_and_resultless(tmp_path: Path) -> None:
    app = create_celery_app(_settings(tmp_path))

    assert app.conf.accept_content == ["json"]
    assert app.conf.task_serializer == "json"
    assert app.conf.task_acks_late is True
    assert app.conf.task_ignore_result is True
    assert app.conf.result_backend is None
    assert app.conf.task_default_queue == FOUNDATION_QUEUE
    assert app.conf.task_routes["data_platform.layer2.intake"]["queue"] == LAYER2_INTAKE_QUEUE
    assert (
        app.conf.task_routes["data_platform.layer2.structured_processing"]["queue"]
        == LAYER2_STRUCTURED_QUEUE
    )
    assert (
        app.conf.task_routes["data_platform.layer2.dispatch_outbox"]["queue"]
        == LAYER2_STRUCTURED_QUEUE
    )
    assert app.conf.broker_transport_options["visibility_timeout"] == 30


@pytest.mark.unit
def test_fastapi_shell_has_docs_and_health_but_no_smoke_routes() -> None:
    app = create_app()
    paths = {path for route in app.routes if isinstance(path := getattr(route, "path", None), str)}

    assert {"/docs", "/docs/oauth2-redirect", "/openapi.json"}.issubset(paths)
    assert "/health" in app.openapi()["paths"]
    assert not any(path.startswith("/api/") for path in paths)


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
def test_safe_command_dispatcher_uses_exact_project_and_no_shell() -> None:
    command = compose_command("f000-test-123", "config")

    assert command[:4] == ["docker", "compose", "--project-name", "f000-test-123"]
    assert "--file" in command
    assert run_command(["git", "--version"], timeout_seconds=5).returncode == 0
    with pytest.raises(ValueError, match="not allowlisted"):
        run_command(["cmd", "/c", "echo unsafe"], timeout_seconds=5)
    with pytest.raises(ValueError, match="exact"):
        compose_command("../../other", "down")
