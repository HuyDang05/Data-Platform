"""Foundation-only composition root for API, worker, and migration roles."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime

import uvicorn
from celery import Celery
from celery.signals import worker_process_init
from fastapi import FastAPI

from data_platform import __version__
from data_platform.foundation.api.app import create_app
from data_platform.foundation.application.ports.smoke import SmokePublisher
from data_platform.foundation.application.use_cases.audit import RecordAudit
from data_platform.foundation.application.use_cases.check_migration import CheckMigration
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.application.use_cases.reconcile_smoke import ReconcileExpiredSmokeRuns
from data_platform.foundation.application.use_cases.smoke import GetSmoke, SubmitSmoke
from data_platform.foundation.contracts.health import migration_namespace_matrix
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.db.audit_repository import SqlAuditRepository
from data_platform.foundation.infrastructure.db.migrations import (
    CombinedMigrationHeadReader,
    OrderedMigrationRunner,
)
from data_platform.foundation.infrastructure.db.session import (
    DatabaseRuntime,
    create_database_runtime,
)
from data_platform.foundation.infrastructure.db.smoke_repository import SqlSmokeRepository
from data_platform.foundation.infrastructure.health.probes import (
    MigrationCompatibilityProbe,
    OperationalDatabaseProbe,
    RedisPingProbe,
)
from data_platform.foundation.infrastructure.queue.celery_app import (
    FOUNDATION_QUEUE,
    create_celery_app,
)
from data_platform.foundation.infrastructure.queue.smoke_publisher import (
    SMOKE_TASK_NAME,
    BoundedSmokePublisher,
)
from data_platform.foundation.workers.smoke_task import SmokeTaskHandler, register_smoke_task
from data_platform.layer1.composition import Layer1Composition, build_layer1_composition
from data_platform.layer5.management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5.management_gateway.application import GatewayUnavailable
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import PlatformError
from data_platform.shared.observability.logging import configure_logging

DEFAULT_SUPPORTED_MIGRATION_HEADS = frozenset({"f000_0001", "l1m03_0002"})
LAYER1_RUN_QUEUE = "layer1.m03.runs.v1"


@dataclass(frozen=True, slots=True)
class RuntimeContainer:
    """Concrete foundation dependencies created only by this composition root."""

    settings: EnvironmentConfiguration
    clock: Clock
    build: ApplicationBuild
    database: DatabaseRuntime
    celery: Celery
    publisher: SmokePublisher
    health: GetHealth
    migration: CheckMigration
    submit_smoke: SubmitSmoke
    get_smoke: GetSmoke
    reconcile_smoke: ReconcileExpiredSmokeRuns
    record_audit: RecordAudit
    layer1: Layer1Composition


def _build_identity_from_environment() -> ApplicationBuild:
    source_revision = os.environ.get("DATA_PLATFORM_SOURCE_REVISION")
    built_at = os.environ.get("DATA_PLATFORM_BUILT_AT")
    if source_revision is None or built_at is None:
        raise ValueError("DATA_PLATFORM_SOURCE_REVISION and DATA_PLATFORM_BUILT_AT are required")
    application_version = os.environ.get("DATA_PLATFORM_APP_VERSION", __version__)
    migration_heads = frozenset(
        head.strip()
        for head in os.environ.get(
            "DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS", ",".join(DEFAULT_SUPPORTED_MIGRATION_HEADS)
        ).split(",")
        if head.strip()
    )
    return ApplicationBuild(
        application_name="data-platform",
        application_version=application_version,
        source_revision=source_revision,
        built_at=datetime.fromisoformat(built_at.replace("Z", "+00:00")),
        supported_migration_heads=migration_heads,
    )


def build_runtime(
    *,
    settings: EnvironmentConfiguration | None = None,
    clock: Clock | None = None,
    build: ApplicationBuild | None = None,
) -> RuntimeContainer:
    """Validate foundation configuration and construct its adapters exactly once."""
    configure_logging()
    runtime_settings = settings or EnvironmentConfiguration()
    runtime_clock = clock or SystemClock()
    runtime_build = build or _build_identity_from_environment()
    database = create_database_runtime(runtime_settings)
    celery = create_celery_app(runtime_settings)
    repository = SqlSmokeRepository(database)
    record_audit = RecordAudit(SqlAuditRepository(database), runtime_clock, runtime_build)
    publisher = BoundedSmokePublisher(
        celery,
        runtime_clock,
        timeout_seconds=runtime_settings.publish_timeout_seconds,
    )
    submit_smoke = SubmitSmoke(
        repository,
        publisher,
        runtime_clock,
        runtime_build,
        deadline_seconds=runtime_settings.smoke_deadline_seconds,
        retention_hours=runtime_settings.result_retention_hours,
    )
    get_smoke = GetSmoke(
        repository,
        runtime_clock,
        runtime_build,
        retention_hours=runtime_settings.result_retention_hours,
    )
    reconcile_smoke = ReconcileExpiredSmokeRuns(
        repository,
        runtime_clock,
        retention_hours=runtime_settings.result_retention_hours,
    )
    register_smoke_task(
        celery,
        SmokeTaskHandler(
            repository,
            runtime_clock,
            max_attempts=runtime_settings.max_execution_attempts,
            retention_hours=runtime_settings.result_retention_hours,
            redelivery_after_seconds=runtime_settings.broker_visibility_timeout_seconds,
            audit=record_audit,
        ),
        task_name=SMOKE_TASK_NAME,
        max_attempts=runtime_settings.max_execution_attempts,
        soft_time_limit=runtime_settings.worker_soft_limit_seconds,
        hard_time_limit=runtime_settings.worker_hard_limit_seconds,
    )
    migration = CheckMigration(CombinedMigrationHeadReader(database.engine), runtime_build)
    health = GetHealth(
        operational_database_probe=OperationalDatabaseProbe(database.engine),
        migration_probe=MigrationCompatibilityProbe(migration),
        broker_probe=RedisPingProbe(
            runtime_settings.broker_connection_url(),
            timeout_seconds=runtime_settings.health_check_timeout_seconds,
        ),
        build=runtime_build,
        clock=runtime_clock,
        check_timeout_seconds=runtime_settings.health_check_timeout_seconds,
        overall_timeout_seconds=runtime_settings.health_overall_timeout_seconds,
    )
    layer1 = build_layer1_composition(
        database=database,
        celery=celery,
        credential_store_root=(
            runtime_settings.credential_store_root or runtime_settings.secret_root
        ),
        enable_google_drive_runtime=runtime_settings.google_drive_runtime_enabled,
    )
    return RuntimeContainer(
        settings=runtime_settings,
        clock=runtime_clock,
        build=runtime_build,
        database=database,
        celery=celery,
        publisher=publisher,
        health=health,
        migration=migration,
        submit_smoke=submit_smoke,
        get_smoke=get_smoke,
        reconcile_smoke=reconcile_smoke,
        record_audit=record_audit,
        layer1=layer1,
    )


def create_api_process(container: RuntimeContainer | None = None) -> FastAPI:
    """Compose the foundation API process with deterministic cleanup."""
    runtime = container or build_runtime()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.container = runtime
        try:
            runtime.reconcile_smoke.execute()
            yield
        finally:
            runtime.database.close()

    app = create_app(
        lifespan=lifespan,
        health_use_case=runtime.health,
        submit_smoke=runtime.submit_smoke,
        get_smoke=runtime.get_smoke,
        record_audit=runtime.record_audit,
        settings=runtime.settings,
        clock=runtime.clock,
    )
    app.state.container = runtime
    app.state.management_gateway = runtime.layer1.management_gateway
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    return app


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a foundation process role")
    parser.add_argument("role", choices=("api", "worker", "migrate", "migration-status"))
    return parser


def _worker_arguments(*, platform: str = sys.platform) -> list[str]:
    """Select a Celery pool compatible with the current process platform."""
    arguments = [
        "worker",
        "--loglevel=INFO",
        f"--queues={FOUNDATION_QUEUE},{LAYER1_RUN_QUEUE}",
    ]
    if platform == "win32":
        arguments.append("--pool=solo")
    return arguments


def _print_platform_error(error: PlatformError) -> None:
    print(
        json.dumps(
            {
                "status": "failed",
                "code": error.code,
                "message": error.message,
                "retryable": error.retryable,
                "details": dict(error.details) or None,
            },
            sort_keys=True,
        )
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Start exactly one foundation role from the application image."""
    arguments = _argument_parser().parse_args(argv)
    runtime = build_runtime()
    if arguments.role == "migrate":
        try:
            try:
                foundation_result, layer1_result = OrderedMigrationRunner(
                    runtime.database.engine
                ).upgrade()
            except PlatformError as error:
                _print_platform_error(error)
                return 2
            print(
                json.dumps(
                    {
                        "status": "succeeded",
                        "foundation": foundation_result.as_dict(),
                        "layer1": layer1_result.as_dict(),
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
            runtime.database.close()
    if arguments.role == "migration-status":
        try:
            print(
                json.dumps(
                    {
                        **runtime.migration.execute().as_dict(),
                        "migration_namespaces": migration_namespace_matrix(),
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
            runtime.database.close()
    try:
        runtime.migration.require_compatible()
    except PlatformError as error:
        _print_platform_error(error)
        runtime.database.close()
        return 2
    if arguments.role == "api":
        uvicorn.run(
            create_api_process(runtime),
            host=runtime.settings.bind_host,
            port=runtime.settings.api_port,
            log_config=None,
        )
        return 0

    def reset_database_pool_after_fork(**_: object) -> None:
        runtime.database.reset_after_fork()

    worker_process_init.connect(reset_database_pool_after_fork, weak=False)
    try:
        runtime.celery.worker_main(_worker_arguments())
        return 0
    finally:
        worker_process_init.disconnect(reset_database_pool_after_fork)
        runtime.database.close()


if __name__ == "__main__":
    raise SystemExit(main())
