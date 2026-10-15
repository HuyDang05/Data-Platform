from __future__ import annotations

from types import SimpleNamespace
from uuid import UUID

import pytest
from fastapi import FastAPI

from data_platform.demo import __main__ as demo_main
from data_platform.demo import runtime as demo_runtime
from data_platform.layer1.source_registry.domain.configuration import AdapterPin
from data_platform.layer1.source_registry.domain.enums import SourceType

pytestmark = pytest.mark.unit
CREDENTIAL_ID = UUID("018f0000-0000-7000-8000-000000000003")


def test_demo_fact_directories_are_scoped_and_postgresql_only() -> None:
    owner = demo_runtime.DemoOwnerDirectory("tenant-development").get_owner("team")
    credentials = demo_runtime.DemoCredentialDirectory("tenant-development", CREDENTIAL_ID)
    descriptors = demo_runtime.DemoAdapterDescriptorDirectory()

    credential = credentials.get_credential(CREDENTIAL_ID)
    descriptor = descriptors.select_for_new_config(SourceType.POSTGRESQL, 1)

    assert owner.organization_id == "tenant-development"
    assert credential is not None and credential.reference_id == CREDENTIAL_ID
    assert credentials.get_credential(UUID(int=4)) is None
    assert descriptor is not None and descriptor.key == "postgresql"
    assert descriptors.select_for_new_config(SourceType.POSTGRESQL, 2) is None
    assert descriptors.select_for_new_config(SourceType.MONGODB, 1) is None
    pin = AdapterPin(descriptor.key, descriptor.version, descriptor.checksum)
    assert descriptors.get_exact(SourceType.POSTGRESQL, pin) == descriptor
    assert descriptors.get_exact(SourceType.MONGODB, pin) is None


def test_demo_disabled_ports_fail_closed_or_return_no_unreviewed_fact() -> None:
    assert demo_runtime.DemoPublishFactReader().get_publish_fact(UUID(int=1), UUID(int=2)) is None
    with pytest.raises(RuntimeError, match="outside the Demo"):
        demo_runtime.DisabledDemoOutboxPublisher().publish(SimpleNamespace())  # type: ignore[arg-type]


def test_build_demo_runtime_composes_without_touching_global_bootstrap(monkeypatch: object) -> None:
    settings = SimpleNamespace(
        tenant_id="tenant-development",
        operational_user="postgres.project",
        operational_password_file="password-file",  # noqa: S106 - synthetic path
    )
    foundation = SimpleNamespace(
        settings=settings,
        database=SimpleNamespace(session_factory="sessions"),
        clock="clock",
    )
    registry = SimpleNamespace()
    service = SimpleNamespace()
    patch = pytest.MonkeyPatch()
    patch.setattr(demo_runtime, "build_runtime", lambda **_: foundation)
    patch.setattr(demo_runtime, "build_operational_postgresql_adapter", lambda **_: "adapter")
    patch.setattr(demo_runtime, "build_source_registry_container", lambda **_: registry)
    patch.setattr(demo_runtime, "SqlM03SourceRegistryGateway", lambda *_: "gateway")
    patch.setattr(demo_runtime, "SqlSourcePublicationParticipant", lambda: "publisher")
    patch.setattr(demo_runtime, "SynchronousPostgreSQLWorkflow", lambda **_: "workflow")
    patch.setattr(demo_runtime, "DemoManagementService", lambda *_: service)
    try:
        result = demo_runtime.build_demo_runtime()
    finally:
        patch.undo()

    assert result.foundation is foundation
    assert result.source_registry is registry
    assert result.service is service
    assert result.m03 == "workflow"


def test_demo_entrypoint_checks_foundation_migration_and_closes(monkeypatch: object) -> None:
    calls: list[str] = []
    runtime = SimpleNamespace(
        foundation=SimpleNamespace(
            migration=SimpleNamespace(require_compatible=lambda: calls.append("migration")),
            settings=SimpleNamespace(bind_host="127.0.0.1", api_port=8000),
        ),
        close=lambda: calls.append("close"),
    )
    patch = pytest.MonkeyPatch()
    patch.setattr(demo_main, "build_demo_runtime", lambda: runtime)
    patch.setattr(demo_main, "create_demo_process", lambda _: FastAPI())
    patch.setattr(demo_main.uvicorn, "run", lambda *_, **__: calls.append("serve"))
    try:
        demo_main.main()
    finally:
        patch.undo()

    assert calls == ["migration", "serve", "close"]


def test_create_demo_process_serves_static_console_and_exposes_runtime() -> None:
    captured: dict[str, object] = {}
    app = FastAPI()
    runtime = SimpleNamespace(
        service="service",
        m03="workflow",
        foundation=SimpleNamespace(health="health"),
    )
    patch = pytest.MonkeyPatch()

    def create_app(**values: object) -> FastAPI:
        captured.update(values)
        return app

    patch.setattr(demo_runtime, "create_demo_app", create_app)
    try:
        result = demo_runtime.create_demo_process(runtime)  # type: ignore[arg-type]
    finally:
        patch.undo()

    assert result is app
    assert result.state.demo_runtime is runtime
    assert captured["service"] == "service"
    assert captured["health"] == "health"
    assert captured["workflow"] == "workflow"


def test_demo_runtime_close_disposes_foundation_database() -> None:
    calls: list[str] = []
    runtime = demo_runtime.DemoRuntime(
        foundation=SimpleNamespace(database=SimpleNamespace(close=lambda: calls.append("closed"))),  # type: ignore[arg-type]
        source_registry=SimpleNamespace(),  # type: ignore[arg-type]
        service=SimpleNamespace(),  # type: ignore[arg-type]
        m03=SimpleNamespace(),  # type: ignore[arg-type]
    )

    runtime.close()

    assert calls == ["closed"]
