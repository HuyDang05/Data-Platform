"""Composition, process shell, and safe command tests for foundation."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from scripts.dev import (
    ProfileConfig,
    collect_doctor_report,
    compose_command,
    compose_environment,
    run_command,
    up,
)

from data_platform.bootstrap import (
    Layer2ExtendedModuleBinding,
    build_runtime,
    create_api_process,
)
from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.queue.celery_app import (
    FOUNDATION_QUEUE,
    create_celery_app,
)
from data_platform.layer2.composition import ModuleReadiness
from data_platform.layer2.processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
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
    return EnvironmentConfiguration(
        _env_file=None,
        **{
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
            "broker_host": None,
            "broker_port": None,
            "broker_database": None,
            "broker_user": None,
            "broker_password_file": None,
            "broker_tls": None,
        },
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
    assert app.conf.broker_pool_limit == 1
    # A capped managed Redis must never make a worker exit after N reconnects.
    assert app.conf.broker_connection_retry is True
    assert app.conf.broker_connection_max_retries is None
    assert app.conf.task_default_queue == FOUNDATION_QUEUE
    assert app.conf.task_routes == {"data_platform.foundation.smoke": {"queue": FOUNDATION_QUEUE}}
    assert app.conf.worker_enable_remote_control is False


@pytest.mark.unit
def test_celery_shell_uses_managed_broker_credentials_from_file(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    broker_password = settings.secret_root / "broker"
    broker_password.write_text("synthetic broker value", encoding="utf-8")
    values = settings.model_dump()
    values.update(
        {
            "broker_host": "redis.example.com",
            "broker_port": 16379,
            "broker_database": 0,
            "broker_user": "default",
            "broker_password_file": broker_password,
            "broker_tls": True,
        }
    )
    managed = EnvironmentConfiguration(_env_file=None, **values)

    app = create_celery_app(managed)

    expected_broker_url = "rediss://default:synthetic%20broker%20value@redis.example.com:16379/0"
    assert app.conf.broker_url == expected_broker_url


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
def test_real_composition_root_registers_extended_workers_only_when_all_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "data_platform.layer2.entity_resolution.composition.seed_development_resolution_catalog",
        lambda *_args, **_kwargs: None,
    )
    values = _settings(tmp_path).model_dump()
    values.update(
        {
            "enable_layer2_runtime": True,
            "layer2_content_root": tmp_path / "layer2",
        }
    )
    settings = EnvironmentConfiguration(_env_file=None, **values)

    def unused_executor(_command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        raise AssertionError("registration must not execute a module handler")

    bindings = tuple(
        Layer2ExtendedModuleBinding(
            module,
            object(),
            unused_executor,
            ModuleReadiness("READY", "test public adapters are composed"),
        )
        for module in ("L2-M06", "L2-M07", "L2-M08")
    )
    runtime = build_runtime(
        settings=settings,
        clock=FixedClock(datetime(2026, 9, 10, tzinfo=UTC)),
        build=_build(),
        layer2_extended_modules=bindings,
    )
    try:
        assert runtime.layer2 is not None and runtime.layer2.business_runtime_mounted
        for task_name in (
            "layer2.m06.consume_semantic_step",
            "layer2.m07.plan_chunk_set",
            "layer2.m08.validate_quality",
        ):
            assert task_name in runtime.celery.tasks
        assert runtime.layer2_management is not None
        assert runtime.layer2_quality is not None
        assert runtime.layer2.module_readiness is not None
        assert all(item.ready for item in runtime.layer2.module_readiness.values())
        api = create_api_process(runtime)
        assert api.state.layer2_quality_runtime is runtime.layer2_quality
        assert (
            "/api/management/v2/layer2/review-tasks/{task_id}/decisions" in api.openapi()["paths"]
        )
    finally:
        runtime.database.close()


@pytest.mark.unit
def test_partial_extended_composition_keeps_legacy_workers_and_reports_not_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An injected M07 runs with the default M06 (M01-M07), never the full M08 policy."""
    monkeypatch.setattr(
        "data_platform.layer2.entity_resolution.composition.seed_development_resolution_catalog",
        lambda *_args, **_kwargs: None,
    )
    values = _settings(tmp_path).model_dump()
    values.update(
        {
            "enable_layer2_runtime": True,
            "layer2_content_root": tmp_path / "layer2",
        }
    )
    settings = EnvironmentConfiguration(_env_file=None, **values)

    def unused_executor(_command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        raise AssertionError("incomplete pipeline must not register the handler")

    runtime = build_runtime(
        settings=settings,
        clock=FixedClock(datetime(2026, 9, 10, tzinfo=UTC)),
        build=_build(),
        layer2_extended_modules=(
            Layer2ExtendedModuleBinding(
                "L2-M07",
                object(),
                unused_executor,
                ModuleReadiness("READY", "M07 test adapters are composed"),
            ),
        ),
    )
    try:
        assert runtime.layer2 is not None and runtime.layer2.module_readiness is not None
        readiness = runtime.layer2.module_readiness
        assert readiness["L2-M06"].state == "READY"
        assert readiness["L2-M07"].state == "READY"
        assert readiness["L2-M08"].state == "NOT_CONFIGURED"
        workflow = runtime.layer2.processing_workflow
        assert workflow is not None and workflow.start_chunking_embedding is not None
    finally:
        runtime.database.close()


@pytest.mark.unit
def test_default_m06_m07_m08_activate_the_manual_m01_m08_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RULE_ONLY M06, LEXICAL M07 and the thesis M08 gate compose the manual M01-M08 policy."""
    monkeypatch.setattr(
        "data_platform.layer2.entity_resolution.composition.seed_development_resolution_catalog",
        lambda *_args, **_kwargs: None,
    )
    values = _settings(tmp_path).model_dump()
    values.update({"enable_layer2_runtime": True, "layer2_content_root": tmp_path / "layer2"})
    settings = EnvironmentConfiguration(_env_file=None, **values)

    runtime = build_runtime(
        settings=settings,
        clock=FixedClock(datetime(2026, 9, 10, tzinfo=UTC)),
        build=_build(),
    )
    try:
        assert runtime.layer2 is not None and runtime.layer2.module_readiness is not None
        readiness = runtime.layer2.module_readiness
        assert readiness["L2-M06"].state == "READY"
        assert readiness["L2-M07"].state == "READY"
        assert readiness["L2-M08"].state == "READY"
        assert runtime.layer2.business_runtime_mounted is True
        workflow = runtime.layer2.processing_workflow
        assert workflow is not None and workflow.start_semantic_enrichment is not None
        assert workflow.start_chunking_embedding is not None
        assert workflow.start_quality_review is not None
        assert "layer2.m07.plan_chunk_set" in runtime.celery.tasks
        assert "layer2.m08.validate_quality" in runtime.celery.tasks
        assert runtime.layer2.chunking_embedding is not None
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
def test_profile_advertises_all_independent_migration_heads(tmp_path: Path) -> None:
    config = ProfileConfig.for_profile("test", run_id="headset", project_root=tmp_path)

    assert config.compose_environment()["DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS"] == (
        "f000_0001,l1m03_0002,l2w5_0001,l3m01_0003"
    )


@pytest.mark.unit
def test_local_profiles_enable_drive_without_manual_environment_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME", raising=False)
    monkeypatch.setattr("scripts.dev._capture", lambda *args, **kwargs: "a" * 40)

    development = ProfileConfig.for_profile(
        "development", run_id="driveauto", project_root=tmp_path
    )
    ci = ProfileConfig.for_profile("ci", run_id="driveci", project_root=tmp_path)

    assert compose_environment(development)["DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME"] == "true"
    assert compose_environment(ci)["DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME"] == "false"

    monkeypatch.setenv("DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME", "false")
    assert compose_environment(development)["DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME"] == "false"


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


@pytest.mark.unit
def test_up_builds_application_image_before_running_migrations(tmp_path: Path) -> None:
    config = ProfileConfig.for_profile("test", run_id="buildbeforemigrate", project_root=tmp_path)

    with patch("scripts.dev.run_command") as run:
        up(config)

    commands = [call.args[0] for call in run.call_args_list]
    assert commands == [
        compose_command(config, "config", "--quiet"),
        compose_command(config, "up", "--detach", "operational-db", "redis"),
        compose_command(config, "build", "api", "worker"),
        compose_command(config, "run", "--rm", "api", "migrate"),
        compose_command(config, "up", "--detach", "api", "worker"),
    ]


@pytest.mark.unit
def test_m06_model_key_is_optional_and_must_live_in_the_secret_root(tmp_path: Path) -> None:
    base = _settings(tmp_path)
    assert base.m06_model_status() == "DISABLED"
    values = base.model_dump()

    missing = EnvironmentConfiguration(
        _env_file=None,
        **{**values, "m06_model_provider": "gemini", "m06_model_api_key_file": None},
    )
    assert missing.m06_model_status() == "KEY_MISSING"

    outside = tmp_path / "outside-key"
    outside.write_text("leaked", encoding="utf-8")
    escaped = EnvironmentConfiguration(
        _env_file=None,
        **{**values, "m06_model_provider": "gemini", "m06_model_api_key_file": outside},
    )
    assert escaped.m06_model_status() == "KEY_MISSING"

    key = base.secret_root / "gemini-api-key"
    key.write_text("  test-key\n", encoding="utf-8")
    configured = EnvironmentConfiguration(
        _env_file=None,
        **{**values, "m06_model_provider": "gemini", "m06_model_api_key_file": key},
    )
    assert configured.m06_model_status() == "CONFIGURED"
    secret = configured.m06_model_api_key()
    assert secret is not None and secret.get_secret_value() == "test-key"


@pytest.mark.parametrize(
    "raw",
    [
        "\ufefftest-key\r\n".encode(),
        "test-key\r\n".encode("utf-16"),
        b'"test-key"\n',
    ],
    ids=["utf8-bom", "utf16-powershell", "quoted"],
)
def test_m06_model_key_file_tolerates_windows_encodings(tmp_path: Path, raw: bytes) -> None:
    base = _settings(tmp_path)
    key = base.secret_root / "gemini-api-key"
    key.write_bytes(raw)
    configured = EnvironmentConfiguration(
        _env_file=None,
        **{**base.model_dump(), "m06_model_provider": "gemini", "m06_model_api_key_file": key},
    )
    secret = configured.m06_model_api_key()
    assert secret is not None and secret.get_secret_value() == "test-key"
