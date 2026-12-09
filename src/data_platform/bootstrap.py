"""Foundation-only composition root for API, worker, and migration roles."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import threading
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Any, cast

import uvicorn
from celery import Celery
from celery.signals import worker_process_init
from fastapi import FastAPI, Request, Response
from sqlalchemy.pool import NullPool

from data_platform import __version__
from data_platform.bootstrap_layer2 import (
    LAYER1_LAYER2_OUTBOX_TASK,
    LAYER2_MAINTENANCE_QUEUE,
    LAYER2_QUEUES,
    Layer2ExtendedModuleBinding,
    _build_layer2_runtime,
)
from data_platform.foundation.api.app import create_app
from data_platform.foundation.application.ports.smoke import SmokePublisher
from data_platform.foundation.application.use_cases.audit import RecordAudit
from data_platform.foundation.application.use_cases.check_migration import CheckMigration
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.application.use_cases.reconcile_smoke import ReconcileExpiredSmokeRuns
from data_platform.foundation.application.use_cases.smoke import GetSmoke, SubmitSmoke
from data_platform.foundation.contracts.health import migration_namespace_matrix
from data_platform.foundation.infrastructure.configuration.settings import (
    EnvironmentConfiguration,
)
from data_platform.foundation.infrastructure.db.audit_repository import SqlAuditRepository
from data_platform.foundation.infrastructure.db.migrations import (
    CombinedMigrationHeadReader,
    Layer3CatalogMigrationRunner,
    Layer3VectorMigrationRunner,
    OrderedMigrationRunner,
)
from data_platform.foundation.infrastructure.db.session import (
    DatabaseRuntime,
    create_database_runtime,
    create_platform_engine,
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
from data_platform.layer1_integration.wiring.composition import (
    Layer1Composition,
    build_layer1_composition,
)
from data_platform.layer2_processing.m08_quality_review.composition import (
    compose_m08,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.unit_of_work import (
    SqlAlchemyUnitOfWork,
)
from data_platform.layer2_processing.m08_quality_review.ports.persistence import (
    UnitOfWork as M08UnitOfWork,
)
from data_platform.layer2_processing.wiring.composition import (
    Layer2FoundationComposition,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.driver import (
    Neo4jRuntime,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.migration_files import (
    apply_graph_migrations,
    graph_migration_status,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.adapters.m08_manifest import (
    M08ManifestAdapter,
    M08ManifestFeedAdapter,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    build_catalog_runtime,
)
from data_platform.layer3_storage.wiring.composition import Layer3Composition
from data_platform.layer3_storage.wiring.runtime import (
    Layer2Readers,
    Layer3Runtime,
    build_layer3_runtime,
)
from data_platform.layer4_access.m01_unified_access.composition import build_unified_access_runtime
from data_platform.layer4_access.m01_unified_access.domain.errors import UnifiedAccessError
from data_platform.layer4_access.m01_unified_access.infrastructure.identity import (
    UnifiedAccessPrincipalMiddleware,
)
from data_platform.layer4_access.m01_unified_access.transport.rest import (
    create_unified_access_router,
    unified_access_error_handler,
)
from data_platform.layer4_access.m08_access_policy.infrastructure import FilePolicyCatalog
from data_platform.layer4_access.wiring import build_layer4_dependencies
from data_platform.layer5_management.m01_management_gateway.access.store import (
    AccessControlError,
    AccessControlStore,
    load_or_create_secret,
)
from data_platform.layer5_management.m01_management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
    Layer3OperationsFacade,
)
from data_platform.layer5_management.m01_management_gateway.common.identity import (
    ManagementIdentityMiddleware,
)
from data_platform.layer5_management.m01_management_gateway.governance.governance_view import (
    GovernancePolicyFacade,
)
from data_platform.layer5_management.m01_management_gateway.knowledge.knowledge_proxy import (
    KnowledgeGatewayBridge,
    KnowledgeGatewayConfig,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_runtime import (
    M01_QUEUE,
    Layer2ManagementFacade,
)
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import PlatformError
from data_platform.shared.observability.logging import configure_logging

DEFAULT_SUPPORTED_MIGRATION_HEADS = frozenset(
    {"f000_0001", "l1m03_0002", "l2w5_0001", "l3m01_0004", "l3m04_0002"}
)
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
    layer2: Layer2FoundationComposition | None = None
    layer2_management: Layer2ManagementFacade | None = None
    layer3: Layer3Composition | None = None
    layer3_runtime: Layer3Runtime | None = None


def _layer3_runtime(runtime: object) -> Layer3Runtime | None:
    value = getattr(runtime, "layer3_runtime", None)
    return value if isinstance(value, Layer3Runtime) else None


def _layer3_queues(runtime: object) -> tuple[str, ...]:
    layer3 = _layer3_runtime(runtime)
    return () if layer3 is None else layer3.queues


def _close_runtime(runtime: RuntimeContainer) -> None:
    """Close Layer 3 stores/drivers first, then the operational database."""
    layer3 = _layer3_runtime(runtime)
    if layer3 is not None:
        layer3.close()
    runtime.database.close()


@dataclass(frozen=True, slots=True)
class MigrationRuntime:
    """Schema-only runtime that never composes table-dependent application layers."""

    database: DatabaseRuntime
    migration: CheckMigration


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
    layer2_extended_modules: tuple[Layer2ExtendedModuleBinding, ...] = (),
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
    catalog_runtime = build_catalog_runtime(None)
    if runtime_settings.enable_layer3_catalog_runtime:
        catalog_runtime = build_catalog_runtime(
            runtime_settings.catalog_database_url().render_as_string(hide_password=False),
            pool_size=runtime_settings.layer3_catalog_pool_size,
            max_overflow=runtime_settings.layer3_catalog_max_overflow,
            engine_factory=partial(create_platform_engine, settings=runtime_settings),
        )
    layer1 = build_layer1_composition(
        database=database,
        celery=celery,
        credential_store_root=(
            runtime_settings.credential_store_root or runtime_settings.secret_root
        ),
        enable_google_drive_runtime=runtime_settings.google_drive_runtime_enabled,
    )
    layer2, layer2_management = _build_layer2_runtime(
        runtime_settings,
        database,
        celery,
        layer1,
        layer2_extended_modules,
    )
    m08_manifest_reader = None
    m08_manifest_feed = None
    if layer2 is not None:
        if layer2.publication is None:
            raise ValueError("durable Layer 2 publication runtime is required")

        def m08_uow() -> M08UnitOfWork:
            return cast(M08UnitOfWork, SqlAlchemyUnitOfWork(database.session_factory))

        m08 = compose_m08(profile=runtime_settings.profile, uow_factory=m08_uow)
        m08_manifest_reader = M08ManifestAdapter(m08.manifest_reader)
        m08_manifest_feed = M08ManifestFeedAdapter(m08.manifest_cursor)
    layer3_runtime = build_layer3_runtime(
        settings=runtime_settings,
        celery=celery,
        catalog_runtime=catalog_runtime,
        manifest_reader=m08_manifest_reader,
        manifest_feed=m08_manifest_feed,
        layer2_readers=Layer2Readers.from_layer2(layer2),
        source_provenance=layer1.asset_provenance,
    )
    layer3 = layer3_runtime.composition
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
        layer3_curated_status=layer3.status,
        # Live: a graph that recovers after start-up replaces the composition.
        layer3_graph_status=lambda: layer3_runtime.composition.graph_status,
        layer3_catalog_status=layer3.catalog_status,
        layer3_catalog_store_health=cast(Any, layer3_runtime.store_health),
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
        layer2=layer2,
        layer2_management=layer2_management,
        layer3=layer3,
        layer3_runtime=layer3_runtime,
    )


def build_migration_runtime(
    *,
    settings: EnvironmentConfiguration | None = None,
    build: ApplicationBuild | None = None,
) -> MigrationRuntime:
    """Build only database and migration services so an old or empty schema can upgrade."""
    configure_logging()
    runtime_settings = settings or EnvironmentConfiguration()
    runtime_build = build or _build_identity_from_environment()
    database = create_database_runtime(runtime_settings)
    return MigrationRuntime(
        database=database,
        migration=CheckMigration(CombinedMigrationHeadReader(database.engine), runtime_build),
    )


GRAPH_RETRY_SECONDS = 30.0


def _start_graph_recovery(runtime: RuntimeContainer, wiring: Any | None) -> None:
    """Re-probe an L3-M03 graph that was down at start-up (e.g. DNS/network) until it is up.

    Updates the health/store status and, when Layer 4 is wired, its graph retriever and planner.
    """
    layer3 = _layer3_runtime(runtime)
    if layer3 is None or layer3.graph_retry is None:
        return

    def loop() -> None:
        while layer3.graph_retry is not None:
            time.sleep(GRAPH_RETRY_SECONDS)
            graph = layer3.recover_graph()
            if graph is not None and wiring is not None:
                wiring.enable_graph(graph)

    threading.Thread(target=loop, name="l3-graph-recovery", daemon=True).start()


def _unified_access(runtime: RuntimeContainer) -> tuple[Any, Any | None]:
    """L4-M01 runtime + its safe audit ring; real dependencies only when enabled."""
    settings = runtime.settings
    if not settings.enable_layer4_unified_access_runtime:
        _start_graph_recovery(runtime, None)
        return build_unified_access_runtime(settings), None
    layer3 = _layer3_runtime(runtime)
    if layer3 is None:
        raise ValueError("enabled L4-M01 requires the Layer 3 runtime")
    chunking = None if runtime.layer2 is None else runtime.layer2.chunking_embedding
    preparation = getattr(chunking, "query_preparation", None)
    warm = getattr(preparation, "warm", None)
    if callable(warm):
        # The dense encoder loads lazily (~30 s on CPU); never on a request's deadline.
        threading.Thread(target=warm, name="l4-dense-warm-up", daemon=True).start()
    wiring = build_layer4_dependencies(
        layer3.composition,
        settings.layer4_access_policy_file,
        query_preparation=preparation,
        audit_journal=settings.layer4_audit_journal_file,
    )
    _start_graph_recovery(runtime, wiring)
    return (
        build_unified_access_runtime(
            settings, dependencies=wiring.dependencies, readiness=wiring.readiness
        ),
        wiring.dependencies.audit,
    )


def _access_control(settings: EnvironmentConfiguration) -> AccessControlStore | None:
    """L5 sign-in store, only in ``accounts`` identity mode (accounts must be provisioned)."""
    if settings.management_identity_mode != "accounts":
        return None
    try:
        return AccessControlStore(
            Path(settings.management_access_file),
            load_or_create_secret(Path(settings.management_session_secret_file)),
            session_ttl_seconds=settings.management_session_ttl_minutes * 60,
        )
    except AccessControlError:
        # The gateway answers 503 ACCOUNTS_NOT_PROVISIONED until the seed script has run.
        return None


def _governance_policies(runtime: RuntimeContainer) -> GovernancePolicyFacade:
    """L5-M06 read-only view of the L4-M08 policy file (independent of the L4 runtime flag)."""
    settings = runtime.settings
    path = Path(settings.layer4_access_policy_file)
    options: dict[str, Any] = {
        "source_file": path.as_posix(),
        "knowledge_principal_roles": tuple(settings.layer4_unified_access_roles),
        "knowledge_organization_id": settings.layer4_unified_access_organization_id
        or settings.tenant_id,
    }
    try:
        return GovernancePolicyFacade(FilePolicyCatalog.load(path), **options)
    except (OSError, ValueError) as error:
        return GovernancePolicyFacade(
            None,
            load_error=f"access policy file could not be loaded ({type(error).__name__})",
            **options,
        )


def _management_organizations(settings: EnvironmentConfiguration) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*settings.layer3_sync_organization_ids, settings.tenant_id)))


def _start_management_prewarm(runtime: RuntimeContainer) -> None:
    """Warm the heavy Control Plane read views in the background (never blocks start-up)."""
    management = runtime.layer2_management
    prewarm = getattr(management, "prewarm", None)
    if not callable(prewarm):
        return
    organizations = _management_organizations(runtime.settings)
    threading.Thread(
        target=prewarm, args=(organizations,), name="management-prewarm", daemon=True
    ).start()


def _invalidate_reads_after_commands(app: FastAPI, runtime: RuntimeContainer) -> None:
    """Any management command may change what the read views show: drop their cache."""
    management = runtime.layer2_management
    invalidate = getattr(management, "invalidate_reads", None)
    if not callable(invalidate):
        return
    # POST routes that only read (governed query, lineage trace) keep the cache.
    read_only = ("/api/management/v1/knowledge/", "/api/management/v1/layer3/lineage")

    @app.middleware("http")
    async def invalidate_after_command(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        path = request.url.path
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and path.startswith("/api/management/")
            and not path.startswith(read_only)
        ):
            invalidate()
        return response


def create_api_process(container: RuntimeContainer | None = None) -> FastAPI:
    """Compose the foundation API process with deterministic cleanup."""
    runtime = container or build_runtime()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.container = runtime
        try:
            runtime.reconcile_smoke.execute()
            if runtime.layer2 is not None:
                runtime.celery.send_task(
                    LAYER1_LAYER2_OUTBOX_TASK,
                    queue=M01_QUEUE,
                    ignore_result=True,
                )
            _start_management_prewarm(runtime)
            yield
        finally:
            _close_runtime(runtime)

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
    _invalidate_reads_after_commands(app, runtime)
    app.state.layer2_management = runtime.layer2_management
    unified_access, layer4_audit = _unified_access(runtime)
    app.state.unified_access = unified_access
    app.state.layer4_audit = layer4_audit
    app.state.governance_policies = _governance_policies(runtime)
    app.state.knowledge_gateway = KnowledgeGatewayBridge(
        unified_access,
        KnowledgeGatewayConfig(
            organization_id=runtime.settings.layer4_unified_access_organization_id
            or runtime.settings.tenant_id,
            roles=tuple(runtime.settings.layer4_unified_access_roles),
            scopes=tuple(runtime.settings.layer4_unified_access_scopes),
            enabled=runtime.settings.enable_layer4_unified_access_runtime,
        ),
        runtime.clock,
    )
    app.add_exception_handler(UnifiedAccessError, unified_access_error_handler)  # type: ignore[arg-type]
    app.add_middleware(
        UnifiedAccessPrincipalMiddleware,
        settings=runtime.settings,
        roles=runtime.settings.layer4_unified_access_roles,
        scopes=runtime.settings.layer4_unified_access_scopes,
        organization_id=runtime.settings.layer4_unified_access_organization_id,
    )
    app.include_router(create_unified_access_router())
    if (
        runtime.layer3 is not None
        and runtime.layer3.metadata_lineage is not None
        and runtime.layer3.metadata_lineage.read_status is not None
        and runtime.layer3.metadata_lineage.resync_manifest is not None
    ):
        app.state.layer3_operations = Layer3OperationsFacade(
            runtime.layer3.metadata_lineage.read_status,
            runtime.layer3.metadata_lineage.resync_manifest,
            head_reader=runtime.layer3.metadata_lineage.resolve_head,
            lineage_reader=runtime.layer3.metadata_lineage.read_lineage,
        )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.state.access_control = _access_control(runtime.settings)
    # Opt-in server-owned identity for /api/management/v1 (local_token / accounts mode).
    app.add_middleware(ManagementIdentityMiddleware, settings=runtime.settings)
    app.include_router(create_management_router())
    return app


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a foundation process role")
    parser.add_argument(
        "role",
        choices=("api", "worker", "scheduler", "migrate", "migrate-layer3", "migration-status"),
    )
    parser.add_argument(
        "--queues",
        help="Comma-separated queues consumed by this worker process",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        help="Worker concurrency. Windows solo workers must use one process each.",
    )
    parser.add_argument("--worker-name", help="Stable Celery worker node name")
    return parser


def _worker_arguments(
    *,
    platform: str = sys.platform,
    queues: str | None = None,
    concurrency: int | None = None,
    worker_name: str | None = None,
    extra_queues: tuple[str, ...] = (),
) -> list[str]:
    """Select a Celery pool compatible with the current process platform.

    ``extra_queues`` are the Layer 3 queues whose tasks this process actually registered.
    """
    if concurrency is not None and concurrency < 1:
        raise ValueError("worker concurrency must be at least one")
    if platform == "win32" and concurrency not in {None, 1}:
        raise ValueError("Windows solo workers require concurrency=1; start multiple processes")
    default_queues = (FOUNDATION_QUEUE, LAYER1_RUN_QUEUE, *LAYER2_QUEUES, LAYER2_MAINTENANCE_QUEUE)
    selected_queues = queues or ",".join(
        dict.fromkeys((*default_queues, *extra_queues))  # stable order, no duplicates
    )
    arguments = [
        "worker",
        "--loglevel=INFO",
        f"--queues={selected_queues}",
        "--without-gossip",
        "--without-mingle",
        "--without-heartbeat",
    ]
    if worker_name:
        arguments.append(f"--hostname={worker_name}@%h")
    if platform == "win32":
        arguments.append("--pool=solo")
        if concurrency is not None:
            arguments.append(f"--concurrency={concurrency}")
    elif concurrency is not None:
        arguments.append(f"--concurrency={concurrency}")
    return arguments


def _scheduler_arguments() -> list[str]:
    # Keep Celery beat's local state file out of the working directory (repo root in dev).
    schedule = Path(tempfile.gettempdir()) / "data-platform-celerybeat-schedule"
    return ["beat", "--loglevel=INFO", f"--schedule={schedule}"]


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


def _migrate_layer3(settings: EnvironmentConfiguration | None = None) -> int:
    """Apply the opt-in Layer 3 namespaces whose runtime is enabled (catalog, vector, graph).

    The core chains (foundation, Layer 1/2, L3-M01) stay with ``migrate``; this role never
    touches them and skips every namespace whose ``enable_layer3_*_runtime`` flag is off.
    """
    configure_logging()
    runtime_settings = settings or EnvironmentConfiguration()
    report: dict[str, object] = {}
    status = "succeeded"
    engine = None
    try:
        if runtime_settings.enable_layer3_catalog_runtime or (
            runtime_settings.enable_layer3_vector_runtime
        ):
            engine = create_platform_engine(
                runtime_settings.operational_database_url(), runtime_settings, poolclass=NullPool
            )
        if runtime_settings.enable_layer3_catalog_runtime and engine is not None:
            report["layer3_catalog"] = Layer3CatalogMigrationRunner(engine).upgrade().as_dict()
        else:
            report["layer3_catalog"] = "NOT_CONFIGURED"
        if runtime_settings.enable_layer3_vector_runtime and engine is not None:
            report["layer3_vector"] = Layer3VectorMigrationRunner(engine).upgrade().as_dict()
        else:
            report["layer3_vector"] = "NOT_CONFIGURED"
    except PlatformError as error:
        _print_platform_error(error)
        return 2
    finally:
        if engine is not None:
            engine.dispose()
    if runtime_settings.enable_layer3_graph_runtime:
        graph = _graph_runtime(runtime_settings)
        try:
            applied = apply_graph_migrations(graph)
            report["layer3_graph"] = {
                "applied": list(applied),
                "status": graph_migration_status(graph),
            }
        except Exception as error:  # driver errors are not PlatformError
            status = "failed"
            report["layer3_graph"] = {"status": "FAILED", "error": type(error).__name__}
        finally:
            graph.close()
    else:
        report["layer3_graph"] = "NOT_CONFIGURED"
    print(json.dumps({"status": status, **report}, sort_keys=True, default=str))
    return 0 if status == "succeeded" else 2


def _graph_runtime(settings: EnvironmentConfiguration) -> Neo4jRuntime:
    if settings.layer3_graph_uri is None or settings.layer3_graph_username is None:
        raise ValueError("Layer 3 graph runtime is not configured")
    return Neo4jRuntime(
        uri=settings.layer3_graph_uri,
        username=settings.layer3_graph_username,
        password=settings.layer3_graph_password().get_secret_value(),
        database=settings.layer3_graph_database,
        connection_timeout_seconds=settings.layer3_graph_connection_timeout_seconds,
        max_retry_seconds=settings.layer3_graph_max_retry_seconds,
        max_connection_pool_size=settings.layer3_graph_max_connection_pool_size,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Start exactly one foundation role from the application image."""
    arguments = _argument_parser().parse_args(argv)
    if arguments.role == "migrate":
        migration_runtime = build_migration_runtime()
        try:
            try:
                foundation_result, layer1_result, layer2_result, layer3_result = (
                    OrderedMigrationRunner(migration_runtime.database.engine).upgrade()
                )
            except PlatformError as error:
                _print_platform_error(error)
                return 2
            print(
                json.dumps(
                    {
                        "status": "succeeded",
                        "foundation": foundation_result.as_dict(),
                        "layer1": layer1_result.as_dict(),
                        "layer2": layer2_result.as_dict(),
                        "layer3": layer3_result.as_dict(),
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
            migration_runtime.database.close()
    if arguments.role == "migrate-layer3":
        return _migrate_layer3()
    if arguments.role == "migration-status":
        migration_runtime = build_migration_runtime()
        try:
            print(
                json.dumps(
                    {
                        **migration_runtime.migration.execute().as_dict(),
                        "migration_namespaces": migration_namespace_matrix(),
                    },
                    sort_keys=True,
                )
            )
            return 0
        finally:
            migration_runtime.database.close()
    runtime = build_runtime()
    try:
        runtime.migration.require_compatible()
    except PlatformError as error:
        _print_platform_error(error)
        _close_runtime(runtime)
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
        layer3 = _layer3_runtime(runtime)
        if layer3 is not None:
            layer3.reset_after_fork()

    if arguments.role == "scheduler":
        try:
            runtime.celery.start(_scheduler_arguments())
            return 0
        finally:
            _close_runtime(runtime)

    worker_process_init.connect(reset_database_pool_after_fork, weak=False)
    try:
        runtime.celery.worker_main(
            _worker_arguments(
                queues=arguments.queues,
                concurrency=arguments.concurrency,
                worker_name=arguments.worker_name,
                extra_queues=_layer3_queues(runtime),
            )
        )
        return 0
    finally:
        worker_process_init.disconnect(reset_database_pool_after_fork)
        _close_runtime(runtime)


if __name__ == "__main__":
    raise SystemExit(main())
