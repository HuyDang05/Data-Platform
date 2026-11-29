"""Foundation-only composition root for API, worker, and migration roles."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
import os
import sys
import tempfile
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID, uuid4

import uvicorn
from celery import Celery
from celery.signals import worker_process_init
from fastapi import FastAPI, Request, Response
from sqlalchemy import create_engine, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.pool import NullPool

from data_platform import __version__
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
    transaction_pool_connect_args,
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
from data_platform.layer1.contracts.v1 import ConnectorReadReferenceV1, PublishedAssetV1
from data_platform.layer1.validation_discovery.infrastructure.db.models import OutboxEventRow
from data_platform.layer2.chunking_embedding.composition import (
    build_chunking_embedding_runtime,
)
from data_platform.layer2.chunking_embedding.infrastructure.db.store import (
    SqlM07StoreUnitOfWorkFactory,
)
from data_platform.layer2.chunking_embedding.infrastructure.embedding.sentence_transformer import (
    compose_dense_encoder,
)
from data_platform.layer2.cleaning_normalization.infrastructure.db import (
    SqlNormalizationUnitOfWorkFactory,
    SqlPolicyRegistry,
)
from data_platform.layer2.cleaning_normalization.infrastructure.policy_catalog import (
    StaticPolicyCatalog,
    build_development_policy_catalog,
)
from data_platform.layer2.composition import (
    Layer2CapabilityGate,
    Layer2FoundationComposition,
    ModuleReadiness,
    build_layer2_foundation_composition,
)
from data_platform.layer2.database_api_mcp_ingestion.application.status import status_state
from data_platform.layer2.database_api_mcp_ingestion.domain import SourceBinding
from data_platform.layer2.database_api_mcp_ingestion.domain.errors import (
    BindingError,
    IngestionError,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.db import (
    SqlIngestionUnitOfWork,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.layer1_reader import (
    Layer1StructuredReaderAdapter,
)
from data_platform.layer2.database_api_mcp_ingestion.ports import (
    UnitOfWorkFactory as IngestionUnitOfWorkFactory,
)
from data_platform.layer2.document_extraction.infrastructure.content import (
    LocalDocumentArtifactStore,
)
from data_platform.layer2.document_extraction.infrastructure.content import (
    build_local_content_store as build_extraction_content_store,
)
from data_platform.layer2.document_extraction.infrastructure.content.local import (
    LocalExtractionContentStore,
)
from data_platform.layer2.document_extraction.infrastructure.db import SqlExtractionUnitOfWork
from data_platform.layer2.document_extraction.infrastructure.parser_registry import (
    StaticParserRegistry,
)
from data_platform.layer2.document_extraction.infrastructure.parsers import (
    DocxDocumentParser,
    PdfDocumentParser,
    StrictTextParser,
)
from data_platform.layer2.document_extraction.ports import (
    UnitOfWorkFactory as ExtractionUnitOfWorkFactory,
)
from data_platform.layer2.entity_resolution.application import ReadResolutionPage
from data_platform.layer2.entity_resolution.application.queries.read_resolution_v2 import (
    ReadResolutionV2,
)
from data_platform.layer2.entity_resolution.infrastructure import (
    LocalContentStore as LocalResolutionContentStore,
)
from data_platform.layer2.entity_resolution.infrastructure import (
    ObjectResolutionContentStore,
    OrganizationBlockKeyProvider,
    SqlBlockingIndex,
    SqlResolutionPolicyCatalog,
)
from data_platform.layer2.entity_resolution.infrastructure.db.unit_of_work import (
    SqlResolutionUnitOfWorkFactory,
)
from data_platform.layer2.entity_resolution.infrastructure.reader_v2_durable import (
    DurableResolutionReaderV2Store,
)
from data_platform.layer2.processing_workflow.domain import WorkflowPolicy
from data_platform.layer2.processing_workflow.domain.errors import ConflictError
from data_platform.layer2.processing_workflow.infrastructure.db import (
    SqlDeliveryStore,
    SqlWorkflowStore,
)
from data_platform.layer2.processing_workflow.infrastructure.db import (
    SqlUnitOfWork as SqlWorkflowUnitOfWork,
)
from data_platform.layer2.processing_workflow.infrastructure.db.models import ProcessingRunRow
from data_platform.layer2.processing_workflow.infrastructure.messaging.dispatcher import (
    OutboxDispatcher,
)
from data_platform.layer2.processing_workflow.ports.messaging import DeliveryIntent
from data_platform.layer2.processing_workflow.public.v1 import (
    CheckpointReferenceV1,
    ManifestIntakeReceiptV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2.processing_workflow.workers.tasks import consume_manifest_task
from data_platform.layer2.publication.composition import build_publication_runtime
from data_platform.layer2.publication.infrastructure.db import SqlArtifactCatalog
from data_platform.layer2.publication.infrastructure.encryption import EnvelopeCipher
from data_platform.layer2.publication.infrastructure.final_publication_v3 import (
    DurableFinalPublicationBridgeV3,
    FinalPublicationArtifactV3,
)
from data_platform.layer2.publication.infrastructure.module_content import (
    ObjectExtractionContentStore,
    ObjectNormalizationContentStore,
    ObjectRawContentStore,
)
from data_platform.layer2.publication.infrastructure.object_document import (
    ObjectDocumentArtifactStore,
)
from data_platform.layer2.publication.infrastructure.storage import (
    HttpS3Client,
    LocalObjectStore,
    S3CompatibleObjectStore,
)
from data_platform.layer2.quality_inputs import (
    QualityRunInputReader,
    SemanticReviewOwnerAdapter,
)
from data_platform.layer2.quality_review.composition import (
    build_thesis_quality_runtime,
    compose_m08,
)
from data_platform.layer2.quality_review.infrastructure.db.unit_of_work import (
    SqlAlchemyUnitOfWork,
)
from data_platform.layer2.quality_review.ports.persistence import UnitOfWork as M08UnitOfWork
from data_platform.layer2.runtime_executors import (
    ChunkingEmbeddingStepExecutor,
    DocumentExtractionExecutor,
    EntityResolutionExecutor,
    MongoNormalizationExecutor,
    QualityReviewStepExecutor,
    SemanticEnrichmentStepExecutor,
)
from data_platform.layer2.runtime_executors import (
    failure_status as downstream_failure_status,
)
from data_platform.layer2.semantic_enrichment.application.model_assist import (
    AssistLimits,
    ModelAssist,
)
from data_platform.layer2.semantic_enrichment.composition import (
    build_semantic_enrichment_runtime,
)
from data_platform.layer2.semantic_enrichment.infrastructure.db.unit_of_work import (
    SqlSemanticUnitOfWorkFactory,
)
from data_platform.layer2.semantic_enrichment.infrastructure.model.gemini import (
    GeminiDocumentReader,
    prompt_digest,
)
from data_platform.layer2.semantic_enrichment.infrastructure.policy_registry import (
    SqlSemanticPolicyRegistry,
    seed_development_semantic_registry,
)
from data_platform.layer2.semantic_enrichment.infrastructure.upstream import (
    EntityPublicAdapter,
    NormalizationV1Bridge,
)
from data_platform.layer2.semantic_enrichment.ports.policies import ModelProfile
from data_platform.layer2.worker_registry import (
    configured_step_worker_routes,
    register_layer2_step_workers,
)
from data_platform.layer3.composition import Layer3Composition
from data_platform.layer3.knowledge_graph.infrastructure.neo4j.driver import Neo4jRuntime
from data_platform.layer3.knowledge_graph.infrastructure.neo4j.migration_files import (
    apply_graph_migrations,
    graph_migration_status,
)
from data_platform.layer3.metadata_lineage.infrastructure.adapters.m08_manifest import (
    M08ManifestAdapter,
    M08ManifestFeedAdapter,
)
from data_platform.layer3.metadata_lineage.infrastructure.db.runtime import build_catalog_runtime
from data_platform.layer3.runtime import Layer2Readers, Layer3Runtime, build_layer3_runtime
from data_platform.layer4.access_policy.adapters import FilePolicyCatalog
from data_platform.layer4.unified_access.composition import build_unified_access_runtime
from data_platform.layer4.unified_access.domain.errors import UnifiedAccessError
from data_platform.layer4.unified_access.infrastructure.identity import (
    UnifiedAccessPrincipalMiddleware,
)
from data_platform.layer4.unified_access.transport.rest import (
    create_unified_access_router,
    unified_access_error_handler,
)
from data_platform.layer4.wiring import build_layer4_dependencies
from data_platform.layer5.management_gateway.api import (
    create_layer2_quality_v2_router,
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5.management_gateway.api_v2 import TrustedPrincipalMiddleware
from data_platform.layer5.management_gateway.application import (
    GatewayUnavailable,
    Layer3OperationsFacade,
)
from data_platform.layer5.management_gateway.governance_view import GovernancePolicyFacade
from data_platform.layer5.management_gateway.identity import ManagementIdentityMiddleware
from data_platform.layer5.management_gateway.knowledge_proxy import (
    KnowledgeGatewayBridge,
    KnowledgeGatewayConfig,
)
from data_platform.layer5.management_gateway.layer2_quality_runtime import Layer2QualityRuntime
from data_platform.layer5.management_gateway.layer2_runtime import (
    CONSUME_MANIFEST_TASK,
    M01_QUEUE,
    Layer2ManagementFacade,
)
from data_platform.layer5.management_gateway.upstream_source_preview import (
    UpstreamSourcePreview,
)
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import PlatformError
from data_platform.shared.observability.logging import configure_logging

logger = logging.getLogger(__name__)

#: Seconds the Layer 2 run projection is shared by concurrent management requests (README L5 load).
RUNS_PROJECTION_CACHE_SECONDS = 3.0
#: Seconds a Layer 1 source projection (names/assets) is shared between run views.
SOURCE_PROJECTION_CACHE_SECONDS = 15.0
#: Beyond the TTL a read view is served for up to this long while one background refresh runs.
READ_VIEW_STALE_SECONDS = 30.0

DEFAULT_SUPPORTED_MIGRATION_HEADS = frozenset(
    {"f000_0001", "l1m03_0002", "l2w5_0001", "l3m01_0004", "l3m04_0002"}
)
LAYER1_RUN_QUEUE = "layer1.m03.runs.v1"
LAYER2_QUEUES = (
    M01_QUEUE,
    "layer2.m02.nosql-ingestion.v1",
    "layer2.m03.document-extraction.v1",
    "layer2.m04.normalization.v1",
    "layer2.m04.recovery.v1",
    "layer2.m05.entity-resolution.v1",
    "layer2.m06.semantic-enrichment.v1",
    "layer2.m07.chunking-embedding.v1",
    "layer2.m08.quality-review.v1",
    "layer2.status.v1",
    "layer2.recovery.v1",
)
LAYER2_MAINTENANCE_QUEUE = "layer2.maintenance.v1"
LAYER1_LAYER2_OUTBOX_TASK = "layer1.m03.dispatch_layer2_publications"
M02_PROCESS_TASK = "layer2.m02.process_step"
LAYER2_RECOVERY_TASK = "layer2.m01.recover_runtime"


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
    layer2_quality: Layer2QualityRuntime | None = None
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


@dataclass(frozen=True, slots=True)
class Layer2ExtendedModuleBinding:
    """A public module facade plus its M01 command adapter and truthful readiness."""

    module: Literal["L2-M06", "L2-M07", "L2-M08"]
    runtime: object
    execute: Callable[[ProcessingStepCommandV1], ProcessingStepStatusV1]
    readiness: ModuleReadiness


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


def _build_layer2_runtime(
    settings: EnvironmentConfiguration,
    database: DatabaseRuntime,
    celery: Celery,
    layer1: Layer1Composition,
    extended_modules: tuple[Layer2ExtendedModuleBinding, ...] = (),
) -> tuple[Layer2FoundationComposition | None, Layer2ManagementFacade | None]:
    if not settings.enable_layer2_runtime:
        return None, None
    root = settings.layer2_content_root
    production_like = settings.profile == "production_like"
    if not production_like and root is None:  # pragma: no cover - settings owns this invariant
        raise ValueError("layer2_content_root is required")
    profile: Literal["development", "checkpoint", "production_like"] = (
        "production_like"
        if production_like
        else ("development" if settings.profile == "development" else "checkpoint")
    )
    object_store: Any
    extraction_content: Any
    resolution_content_store: Any

    if production_like:
        if (
            settings.layer2_artifact_store_endpoint is None
            or settings.layer2_artifact_store_access_key_id is None
            or settings.layer2_artifact_store_region is None
            or settings.layer2_artifact_store_bucket is None
            or settings.layer2_encryption_key_version is None
        ):  # pragma: no cover - settings validation owns this invariant
            raise ValueError("production-like artifact configuration is incomplete")
        client = HttpS3Client(
            endpoint=settings.layer2_artifact_store_endpoint,
            access_key=settings.layer2_artifact_store_access_key_id,
            secret_key=settings.layer2_artifact_secret_key().get_secret_value(),
            region=settings.layer2_artifact_store_region,
            timeout_seconds=settings.health_check_timeout_seconds,
        )
        object_store = S3CompatibleObjectStore(client, settings.layer2_artifact_store_bucket)
        try:
            master_key = base64.b64decode(
                settings.layer2_encryption_master_key().get_secret_value(), validate=True
            )
        except ValueError as error:
            raise ValueError("Layer 2 encryption master key must be valid base64") from error
    else:
        if root is None:  # pragma: no cover - settings validation owns this invariant
            raise ValueError("layer2_content_root is required")
        object_store = LocalObjectStore(root / "object-store")
        master_key = hashlib.sha256(
            f"L2-W4-DEVELOPMENT-KEY\0{settings.environment_id}\0{settings.tenant_id}".encode()
        ).digest()
    key_version = settings.layer2_encryption_key_version or "development-kek-v1"
    envelope_cipher = EnvelopeCipher(master_key, key_version)
    publication_runtime = build_publication_runtime(
        profile=profile,
        catalog=SqlArtifactCatalog(database.session_factory),
        object_store=object_store,
        master_key=master_key,
        key_version=key_version,
    )

    def resolve_handoff(
        binding: SourceBinding,
    ) -> tuple[ConnectorReadReferenceV1, PublishedAssetV1]:
        current = layer1.current_asset_lookup(
            binding.organization_id,
            binding.reference_id,
            binding.asset_id,
        )
        if not isinstance(current, tuple) or len(current) != 2:
            raise BindingError("L2-M02-BINDING-MISMATCH")
        return cast(tuple[ConnectorReadReferenceV1, PublishedAssetV1], current)

    structured_reader = Layer1StructuredReaderAdapter(
        layer1.structured_asset_reader,
        resolve_handoff,
    )
    if production_like:
        ingestion_content = ObjectRawContentStore(object_store, envelope_cipher)
        extraction_content = ObjectExtractionContentStore(object_store, envelope_cipher)
        normalization_content = ObjectNormalizationContentStore(object_store, envelope_cipher)
        resolution_content_store = ObjectResolutionContentStore(object_store, envelope_cipher)
        read_raw_reference = extraction_content.read_raw_reference
    else:
        if root is None:  # pragma: no cover - settings validation owns this invariant
            raise ValueError("layer2_content_root is required")
        ingestion_content = None
        extraction_content = build_extraction_content_store(profile, root / "m03")
        extraction_content_impl = cast(LocalExtractionContentStore, extraction_content)
        normalization_content = None
        resolution_content_store = LocalResolutionContentStore(root / "m05")
        read_raw_reference = extraction_content_impl.read_raw_reference
    parsers = StaticParserRegistry(
        PdfDocumentParser(read_raw_reference),
        DocxDocumentParser(read_raw_reference),
        StrictTextParser(read_raw_reference),
    )

    def workflow_uow() -> SqlWorkflowUnitOfWork:
        return SqlWorkflowUnitOfWork(database.session_factory, SqlWorkflowStore)

    def ingestion_uow() -> SqlIngestionUnitOfWork:
        return SqlIngestionUnitOfWork(database.session_factory())

    def extraction_uow() -> SqlExtractionUnitOfWork:
        return SqlExtractionUnitOfWork(database.session_factory)

    normalization_uow_factory = SqlNormalizationUnitOfWorkFactory(database.session_factory)
    resolution_uow_factory = SqlResolutionUnitOfWorkFactory(database.session_factory)
    resolution_policy_catalog = SqlResolutionPolicyCatalog(resolution_uow_factory)
    # The blocking index is organization-wide durable state: candidates across
    # sources and steps (e.g. a PDF mention resolved before the Mongo customer
    # it names) must survive worker restarts in development as well.
    resolution_block_index = SqlBlockingIndex(database.session_factory)
    block_key_provider = (
        OrganizationBlockKeyProvider(master_key, key_version) if production_like else None
    )
    # L2-M06 RULE_ONLY needs no external provider: compose it from M04 (late
    # bound, composed below), the durable M05 V2 graph reader and the
    # persistent M06 registry.  Model-backed modes stay blocked until an
    # operator pins a model profile.
    semantic_holder: dict[str, Any] = {}
    semantic_registry: SqlSemanticPolicyRegistry | None = None
    semantic_runtime: Any = None
    semantic_model: dict[str, Any] = {
        "status": settings.m06_model_status(),
        "provider": settings.m06_model_provider,
        "model": settings.m06_model_name,
        "mode": "RULE_ONLY",
    }
    if not production_like and not any(item.module == "L2-M06" for item in extended_modules):
        semantic_uow = SqlSemanticUnitOfWorkFactory(database.session_factory)
        semantic_registry = SqlSemanticPolicyRegistry(semantic_uow)
        semantic_assist: ModelAssist | None = None
        semantic_mode = "RULE_ONLY"
        semantic_profile = None
        if semantic_model["status"] == "CONFIGURED":

            def read_m06_key() -> str:
                key = settings.m06_model_api_key()
                if key is None:  # removed after startup: fail the call, not the worker
                    raise RuntimeError("M06 model key is no longer available")
                return key.get_secret_value()

            reader = GeminiDocumentReader(
                api_key=read_m06_key,
                model=settings.m06_model_name,
                endpoint=settings.m06_model_endpoint,
                timeout_seconds=settings.m06_model_timeout_seconds,
                thinking_level=settings.m06_model_thinking_level,
            )
            semantic_assist = ModelAssist(
                reader,
                semantic_uow,
                limits=AssistLimits(
                    requests_per_minute=settings.m06_model_requests_per_minute,
                    daily_request_limit=settings.m06_model_daily_request_limit,
                    max_calls_per_step=settings.m06_model_max_calls_per_step,
                ),
            )
            semantic_mode = "SINGLE_AGENT"
            semantic_model.update(
                {
                    "mode": semantic_mode,
                    "profile_digest": reader.profile_digest,
                    "requests_per_minute": settings.m06_model_requests_per_minute,
                    "daily_request_limit": settings.m06_model_daily_request_limit,
                    "max_calls_per_step": settings.m06_model_max_calls_per_step,
                }
            )
            profile_digest_value = reader.profile_digest
            model_name_value = settings.m06_model_name
            endpoint_value = settings.m06_model_endpoint
            timeout_value = int(settings.m06_model_timeout_seconds)

            def semantic_profile(organization_id: str) -> tuple[str, ModelProfile]:
                return profile_digest_value, ModelProfile(
                    organization_id=organization_id,
                    profile_id=f"gemini:{model_name_value}",
                    provider="gemini",
                    endpoint=endpoint_value,
                    secret_ref="settings:m06_model_api_key_file",  # noqa: S106 - a reference, not a value
                    model_digest=hashlib.sha256(model_name_value.encode()).hexdigest(),
                    tokenizer_digest=hashlib.sha256(
                        f"tokenizer:{model_name_value}".encode()
                    ).hexdigest(),
                    prompt_digest=prompt_digest(),
                    timeout_seconds=timeout_value,
                    cost_ceiling_microunits=0,
                    allow_external=True,
                )

        semantic_runtime = build_semantic_enrichment_runtime(
            uow_factory=semantic_uow,
            normalization=NormalizationV1Bridge(
                lambda request: semantic_holder["m04"].resolve_normalization_batch_reference(
                    request
                ),
                lambda request: semantic_holder["m04"].read_normalized_page(request),
            ),
            registry=semantic_registry,
            entities=EntityPublicAdapter(
                ReadResolutionV2(DurableResolutionReaderV2Store(resolution_uow_factory))
            ),
            assist=semantic_assist,
        )
        seeded_semantic_organizations: set[str] = set()
        registry_for_seed = semantic_registry

        def ensure_semantic_registry(organization_id: str) -> None:
            if organization_id not in seeded_semantic_organizations:
                seed_development_semantic_registry(registry_for_seed, organization_id)
                seeded_semantic_organizations.add(organization_id)

        semantic_executor = SemanticEnrichmentStepExecutor(
            semantic_runtime,
            semantic_registry,
            ensure_registry=ensure_semantic_registry,
            heartbeat=lambda command: heartbeat_step(command, "L2-M06"),
            mode=semantic_mode,
            model_profile=semantic_profile,
        )
        extended_modules = (
            *extended_modules,
            Layer2ExtendedModuleBinding(
                "L2-M06",
                semantic_runtime,
                semantic_executor,
                ModuleReadiness(
                    "READY",
                    "RULE_ONLY semantic enrichment over the M04 batch and M05 graph",
                    None,
                ),
            ),
        )
    # L2-M07 (SEMANTIC_TEXT chunks + deterministic LEXICAL profile) needs no
    # external model: compose it from the M04 chunking view (late bound) and
    # the M06 public batch reader.  A dense profile is composed only once an
    # operator pins a local model.
    chunking_runtime: Any = None
    if (
        not production_like
        and semantic_runtime is not None
        and not any(item.module == "L2-M07" for item in extended_modules)
    ):

        def read_chunking_page(request: Any) -> Any:
            reader = getattr(semantic_holder["m04"], "read_chunking_input", None)
            if reader is None:  # pragma: no cover - M04 composition owns this reader
                raise RuntimeError("L2-M07-UPSTREAM-UNAVAILABLE")
            return reader(request)

        dense_encoder, dense_reason = compose_dense_encoder(
            settings.m07_dense_profile,
            settings.m07_model_root or (None if root is None else root.parent / "models"),
        )
        if dense_encoder is None:
            logger.info("L2-M07 dense profile not composed: %s", dense_reason)
        chunking_runtime = build_chunking_embedding_runtime(
            uow_factory=SqlM07StoreUnitOfWorkFactory(database.session_factory),
            read_chunking_page=read_chunking_page,
            semantic_reader=semantic_runtime.reader,
            dense=dense_encoder,
            dense_unavailable_reason=dense_reason,
        )
        extended_modules = (
            *extended_modules,
            Layer2ExtendedModuleBinding(
                "L2-M07",
                chunking_runtime,
                ChunkingEmbeddingStepExecutor(
                    chunking_runtime,
                    heartbeat=lambda command: heartbeat_step(command, "L2-M07"),
                ),
                ModuleReadiness(
                    "READY",
                    "SEMANTIC_TEXT chunks over M04 text + accepted M06 context; LEXICAL profile"
                    + ("" if dense_encoder is None else " + dense " + dense_encoder.profile_id),
                    None,
                ),
            ),
        )
    quality_runtime: Any = None
    # L2-M08 (thesis): one MANUAL run-level quality step over the exact M04-M07
    # outputs of a run, read through public readers; publication is an M08
    # manifest of exact owner references.  M06 review outcomes are applied by
    # M06 itself.
    if (
        not production_like
        and chunking_runtime is not None
        and semantic_runtime is not None
        and not any(item.module == "L2-M08" for item in extended_modules)
    ):

        def read_quality_run(organization_id: str, run_id: Any) -> tuple[Any, Any, Any]:
            with workflow_uow() as uow:
                run = uow.store.get_run(organization_id, run_id)
                if run is None:
                    raise ValueError("L2-M08-RUN-NOT-FOUND")
                snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
                steps = uow.store.list_steps(organization_id, run_id)
            return run, snapshot, steps

        quality_reader = QualityRunInputReader(
            read_run=read_quality_run,
            read_chunking_page=read_chunking_page,
            # Record collections (Mongo) are judged over the exact M04 V1 pages.
            read_normalized_page=lambda request: semantic_holder["m04"].read_normalized_page(
                request
            ),
            entity_reader=ReadResolutionV2(DurableResolutionReaderV2Store(resolution_uow_factory)),
            semantic_reader=semantic_runtime.reader,
            chunking_results=chunking_runtime.results,
        )
        quality_runtime = build_thesis_quality_runtime(
            uow_factory=lambda: SqlAlchemyUnitOfWork(database.session_factory),
            reader=quality_reader,
            owner=(
                SemanticReviewOwnerAdapter(semantic_runtime)
                if getattr(semantic_runtime, "apply_review", None) is not None
                else None
            ),
        )
        extended_modules = (
            *extended_modules,
            Layer2ExtendedModuleBinding(
                "L2-M08",
                quality_runtime,
                QualityReviewStepExecutor(
                    quality_runtime,
                    heartbeat=lambda command: heartbeat_step(command, "L2-M08"),
                ),
                ModuleReadiness(
                    "READY",
                    "Thesis rule bundle "
                    + quality_runtime.bundle_id
                    + " over the exact outputs of document runs (M04-M07) and record runs"
                    " (M04-M06); manifest of exact owner references",
                    None,
                ),
            ),
        )
    extended_by_module = {binding.module: binding for binding in extended_modules}
    if len(extended_by_module) != len(extended_modules):
        raise ValueError("duplicate Layer 2 extended module binding")
    extended_readiness = {
        module: (
            extended_by_module[module].readiness
            if module in extended_by_module
            else ModuleReadiness(
                "NOT_CONFIGURED",
                f"{module} runtime dependencies are not configured",
                "configure the owner public runtime and exact M01 command adapter",
            )
        )
        for module in ("L2-M06", "L2-M07", "L2-M08")
    }
    for module, binding in extended_by_module.items():
        if binding.readiness.ready and binding.runtime is None:
            raise ValueError(f"{module} cannot be READY without its public runtime")
    all_extended_ready = all(item.ready for item in extended_readiness.values())
    semantic_ready = extended_readiness["L2-M06"].ready
    # M07 needs accepted M06 results, not M08: it may run in the intermediate
    # M01-M07 policy while M08 is still being configured.
    chunking_ready = semantic_ready and extended_readiness["L2-M07"].ready
    if not all_extended_ready:
        # M06 (M01-M06 policy) and M06+M07 (M01-M07 policy) can run on their
        # own; M08 needs the full set.
        standalone = {"L2-M06", *(("L2-M07",) if chunking_ready else ())}
        extended_readiness = {
            module: (
                ModuleReadiness(
                    "REGISTERED_NOT_READY",
                    "owner runtime is composed but the M06-M08 pipeline dependency "
                    "set is incomplete",
                    "configure every M06, M07 and M08 binding before activating the full policy",
                )
                if readiness.ready and module not in standalone
                else readiness
            )
            for module, readiness in extended_readiness.items()
        }
    workflow_policy = None
    if chunking_ready and not all_extended_ready:
        chunking_material = (
            "thesis-m01-m07-v1|1.0|deadline=43200|lease=900|M04_AND_M05|MANUAL_M06|"
            "MANUAL_M07|SEMANTIC_TEXT|DOCUMENTS_ONLY|INTERMEDIATE_ONLY"
        )
        workflow_policy = WorkflowPolicy(
            "thesis-m01-m07-v1",
            "1.0",
            hashlib.sha256(chunking_material.encode()).hexdigest(),
            timedelta(hours=12),
            timedelta(minutes=15),
            3,
            7000,
            enable_m05=True,
            enable_m06=True,
            enable_m07=True,
            enable_m08=False,
            semantic_dependency_profile="M04_AND_M05",
            m07_input_profile="SEMANTIC_TEXT",
            completion_mode="INTERMEDIATE_ONLY",
            m06_activation="MANUAL",
            m07_activation="MANUAL",
            m07_asset_scope="DOCUMENTS_ONLY",
        )
    elif semantic_ready and not all_extended_ready:
        semantic_material = (
            "thesis-m01-m06-v1|1.0|deadline=43200|lease=900|M04_AND_M05|MANUAL_M06|"
            "INTERMEDIATE_ONLY|RULE_ONLY"
        )
        workflow_policy = WorkflowPolicy(
            "thesis-m01-m06-v1",
            "1.0",
            hashlib.sha256(semantic_material.encode()).hexdigest(),
            timedelta(hours=12),
            timedelta(minutes=15),
            3,
            7000,
            enable_m05=True,
            enable_m06=True,
            enable_m07=False,
            enable_m08=False,
            semantic_dependency_profile="M04_AND_M05",
            completion_mode="INTERMEDIATE_ONLY",
            m06_activation="MANUAL",
        )
    if all_extended_ready:
        # M06, M07 and M08 are opened by explicit operator actions; M07 embeds
        # documents only, M08 judges and publishes every run (document cohorts
        # and record cohorts).
        policy_material = (
            "thesis-m01-m08-v1|1.0|deadline=43200|lease=900|M04_AND_M05|MANUAL_M06|"
            "MANUAL_M07|MANUAL_M08|SEMANTIC_TEXT|M07_DOCUMENTS_ONLY|M08_ALL_RUNS|FINAL_PUBLISH"
        )
        workflow_policy = WorkflowPolicy(
            "thesis-m01-m08-v1",
            "1.0",
            hashlib.sha256(policy_material.encode()).hexdigest(),
            timedelta(hours=12),
            timedelta(minutes=15),
            3,
            7000,
            enable_m05=True,
            enable_m06=True,
            enable_m07=True,
            enable_m08=True,
            semantic_dependency_profile="M04_AND_M05",
            m07_input_profile="SEMANTIC_TEXT",
            completion_mode="FINAL_PUBLISH",
            m06_activation="MANUAL",
            m07_activation="MANUAL",
            m07_asset_scope="DOCUMENTS_ONLY",
            m08_activation="MANUAL",
        )
    layer2 = build_layer2_foundation_composition(
        Layer2CapabilityGate(
            contract_bridge_passed=True,
            profile=profile,
            enable_processing_workflow=True,
            processing_workflow_checkpoint_approved=True,
            enable_database_api_mcp_ingestion=True,
            database_api_mcp_ingestion_checkpoint_approved=True,
            enable_document_extraction=True,
            document_extraction_checkpoint_approved=True,
            file_reader_v2_enabled=True,
            enable_cleaning_normalization=True,
            cleaning_normalization_checkpoint_approved=True,
            enable_entity_resolution=True,
            entity_resolution_checkpoint_approved=True,
            enable_durable_publication=True,
            enable_semantic_enrichment=semantic_ready,
            enable_chunking_embedding=all_extended_ready or chunking_ready,
            enable_quality_review=all_extended_ready,
        ),
        workflow_uow=workflow_uow,
        nosql_reader=structured_reader,
        nosql_content_root=None if production_like else cast(Path, root) / "m02",
        ingestion_content=ingestion_content,
        ingestion_uow=cast(IngestionUnitOfWorkFactory, ingestion_uow),
        document_reader=layer1.file_asset_reader,
        document_parsers=parsers,
        document_uow=cast(ExtractionUnitOfWorkFactory, extraction_uow),
        document_content=extraction_content,
        normalization_content_root=None if production_like else cast(Path, root) / "m04",
        normalization_content=normalization_content,
        normalization_uow=normalization_uow_factory,
        resolution_uow=resolution_uow_factory,
        resolution_policy_catalog=resolution_policy_catalog,
        resolution_block_index=resolution_block_index,
        resolution_content_store=resolution_content_store,
        resolution_organization_id=(settings.tenant_id if production_like else "*"),
        resolution_block_key_provider=block_key_provider,
        publication_runtime=publication_runtime,
        semantic_enrichment_runtime=(
            extended_by_module["L2-M06"].runtime if "L2-M06" in extended_by_module else None
        ),
        chunking_embedding_runtime=(
            extended_by_module["L2-M07"].runtime
            if "L2-M07" in extended_by_module and (all_extended_ready or chunking_ready)
            else None
        ),
        quality_review_runtime=(
            extended_by_module["L2-M08"].runtime if "L2-M08" in extended_by_module else None
        ),
        extended_readiness=extended_readiness,
        workflow_policy=workflow_policy,
    )
    workflow = layer2.processing_workflow
    if workflow is None:  # pragma: no cover - gate configuration above is closed
        raise ValueError("M01 composition is required")
    ingestion = layer2.database_api_mcp_ingestion
    if ingestion is None:  # pragma: no cover - gate configuration above is closed
        raise ValueError("M02 composition is required")

    semantic_holder["m04"] = layer2.cleaning_normalization
    configured_routes = configured_step_worker_routes(
        {module: readiness.ready for module, readiness in extended_readiness.items()}
    )
    task_by_module: dict[str, tuple[str, str]] = {
        "L2-M02": (M02_PROCESS_TASK, LAYER2_QUEUES[1]),
        "L2-M03": ("layer2.m03.process_step", LAYER2_QUEUES[2]),
        "L2-M04": ("layer2.m04.process_step", LAYER2_QUEUES[3]),
        "L2-M05": ("layer2.m05.process_step", LAYER2_QUEUES[5]),
        **{
            module: (route.task_name, route.queue)
            for module, route in configured_routes.items()
            if module in extended_by_module
        },
    }

    class CeleryStepPublisher:
        def publish(self, delivery: DeliveryIntent) -> None:
            command = ProcessingStepCommandV1.model_validate_json(delivery.payload)
            target = task_by_module.get(command.target_module)
            if target is None:
                raise ValueError("target module worker is not registered")
            celery.send_task(
                target[0],
                args=[delivery.payload.decode("utf-8")],
                queue=target[1],
                ignore_result=True,
            )

    dispatcher = OutboxDispatcher(
        SqlDeliveryStore(database.session_factory),
        CeleryStepPublisher(),
    )

    def command_is_active(command: ProcessingStepCommandV1) -> bool:
        """Discard broker residue after an operator deletes/restarts a process."""
        with workflow.uow_factory() as uow:
            run = uow.store.get_run(command.context.organization_id, command.context.run_id)
            step = uow.store.get_step(command.context.organization_id, command.context.step_run_id)
            return bool(
                run is not None
                and run.state == "RUNNING"
                and step is not None
                and step.run_id == run.run_id
                and step.accepts_token(command.fencing_token)
            )

    def apply_status(status: ProcessingStepStatusV1) -> bool:
        for attempt in range(3):
            try:
                return workflow.apply_step_status(status)
            except ConflictError:
                if attempt == 2:
                    raise
        return False  # pragma: no cover - the bounded loop always returns or raises

    def mark_step_running(command: ProcessingStepCommandV1, module: str) -> None:
        apply_status(
            ProcessingStepStatusV1.model_validate(
                {
                    "status_id": uuid4(),
                    "command_id": command.command_id,
                    "organization_id": command.context.organization_id,
                    "run_id": command.context.run_id,
                    "step_run_id": command.context.step_run_id,
                    "producer_module": module,
                    "state": "RUNNING",
                    "attempt": command.attempt,
                    "fencing_token": command.fencing_token,
                    "retryable": False,
                    "reason_code": None,
                    "checkpoint": None,
                    "output_artifacts": (),
                    "evidence": (),
                    "effect_receipt_id": None,
                    "occurred_at": datetime.now(UTC),
                    "correlation": command.context.correlation,
                }
            )
        )

    def heartbeat_step(command: ProcessingStepCommandV1, module: str) -> None:
        status = ProcessingStepStatusV1.model_validate(
            {
                "status_id": uuid4(),
                "command_id": command.command_id,
                "organization_id": command.context.organization_id,
                "run_id": command.context.run_id,
                "step_run_id": command.context.step_run_id,
                "producer_module": module,
                "state": "CHECKPOINTED",
                "attempt": command.attempt,
                "fencing_token": command.fencing_token,
                "retryable": False,
                "reason_code": None,
                "checkpoint": None,
                "output_artifacts": (),
                "evidence": (),
                "effect_receipt_id": None,
                "occurred_at": datetime.now(UTC),
                "correlation": command.context.correlation,
            }
        )
        if not apply_status(status):
            raise RuntimeError("L2-M01-STALE-COMMAND")

    def apply_status_and_continue(status: ProcessingStepStatusV1) -> None:
        applied = apply_status(status)
        if not applied:
            return
        # Multiple assets commonly finish together. Their status handlers may
        # race on the same run revision; reload and retry instead of failing a
        # healthy step with L2-M01-REVISION-CONFLICT.
        for attempt in range(3):
            try:
                workflow.dispatch_ready_steps(status.organization_id, status.run_id)
                break
            except ConflictError:
                if attempt == 2:
                    raise
        dispatcher.dispatch()

    def consume_layer1_manifest(payload: str) -> dict[str, object]:
        receipt = cast(
            ManifestIntakeReceiptV1,
            consume_manifest_task(workflow, payload.encode("utf-8")),
        )
        dispatched = 0
        if receipt.processing_run_id is not None:
            dispatched = workflow.dispatch_ready_steps(
                receipt.organization_id,
                receipt.processing_run_id,
            )
            dispatcher.dispatch()
        return {
            "outcome": receipt.outcome,
            "processing_run_id": (
                str(receipt.processing_run_id) if receipt.processing_run_id else None
            ),
            "dispatched_steps": dispatched,
        }

    celery.task(
        name=CONSUME_MANIFEST_TASK,
        queue=M01_QUEUE,
        acks_late=True,
        ignore_result=True,
    )(consume_layer1_manifest)

    def process_m02_step(payload: str) -> dict[str, object]:
        command = ProcessingStepCommandV1.model_validate_json(payload)
        if not command_is_active(command):
            return {
                "state": "IGNORED",
                "reason_code": "L2-M01-STALE-COMMAND",
                "step_run_id": str(command.context.step_run_id),
            }
        mark_step_running(command, "L2-M02")
        try:
            intake = ingestion.consume_step(command)
            result = ingestion.ingest_next_batch(command.context.organization_id, intake.session_id)
            pages = 1
            while not result.terminal:
                result = ingestion.ingest_next_batch(
                    command.context.organization_id, intake.session_id
                )
                pages += 1
                if pages % 10 == 0:
                    heartbeat_step(command, "L2-M02")
            root = ingestion.terminalize_collection(
                command.context.organization_id,
                intake.session_id,
                now=datetime.now(UTC),
            )
            with ingestion_uow() as uow:
                checkpoint = uow.store.get_checkpoint(
                    command.context.organization_id, intake.session_id
                )
            if checkpoint is None:
                raise BindingError("L2-M02-NOT-FOUND")
            effect_receipt = hashlib.sha256(
                f"{command.semantic_effect_key}:{root.root_checksum}".encode()
            ).hexdigest()
            status = ProcessingStepStatusV1.model_validate(
                {
                    "status_id": uuid4(),
                    "command_id": command.command_id,
                    "organization_id": command.context.organization_id,
                    "run_id": command.context.run_id,
                    "step_run_id": command.context.step_run_id,
                    "producer_module": "L2-M02",
                    "state": "SUCCEEDED",
                    "attempt": command.attempt,
                    "fencing_token": command.fencing_token,
                    "retryable": False,
                    "reason_code": None,
                    "checkpoint": CheckpointReferenceV1(
                        checkpoint_reference_id=checkpoint.checkpoint_reference_id,
                        owner_module="L2-M02",
                        checkpoint_version="1.0",
                        checkpoint_id=str(checkpoint.checkpoint_reference_id),
                        checksum_sha256=checkpoint.checksum,
                    ),
                    "output_artifacts": (
                        {
                            "artifact_id": root.root_reference_id,
                            "artifact_kind": "RAW_ENVELOPE_COLLECTION",
                            "artifact_version": 1,
                            "checksum_sha256": root.root_checksum,
                        },
                    ),
                    "evidence": (),
                    "effect_receipt_id": effect_receipt,
                    "occurred_at": datetime.now(UTC),
                    "correlation": command.context.correlation,
                }
            )
        except IngestionError as error:
            state = status_state(error)
            status = ProcessingStepStatusV1.model_validate(
                {
                    "status_id": uuid4(),
                    "command_id": command.command_id,
                    "organization_id": command.context.organization_id,
                    "run_id": command.context.run_id,
                    "step_run_id": command.context.step_run_id,
                    "producer_module": "L2-M02",
                    "state": state,
                    "attempt": command.attempt,
                    "fencing_token": command.fencing_token,
                    "retryable": state == "RETRYABLE_FAILED",
                    "reason_code": error.code,
                    "checkpoint": None,
                    "output_artifacts": (),
                    "evidence": (),
                    "effect_receipt_id": None,
                    "occurred_at": datetime.now(UTC),
                    "correlation": command.context.correlation,
                }
            )
        except Exception as error:
            error_type = type(error).__name__
            logger.exception(
                "Layer 2 ingestion step failed: run_id=%s step_run_id=%s",
                command.context.run_id,
                command.context.step_run_id,
                extra={"error_type": error_type},
            )
            retryable = isinstance(
                error, (ConnectionError, OSError, DBAPIError, TimeoutError)
            ) or error_type in {
                "AutoReconnect",
                "ConnectionFailure",
                "NetworkTimeout",
                "ServerSelectionTimeoutError",
            }
            status = downstream_failure_status(
                command,
                producer_module="L2-M02",
                reason_code=(
                    "L2-M02-UPSTREAM-UNAVAILABLE" if retryable else "L2-M02-EXECUTION-FAILED"
                ),
                retryable=retryable,
            )
        apply_status_and_continue(status)
        return {"state": status.state, "step_run_id": str(status.step_run_id)}

    celery.task(
        name=M02_PROCESS_TASK,
        queue=LAYER2_QUEUES[1],
        acks_late=True,
        ignore_result=True,
        autoretry_for=(Exception,),
        retry_backoff=True,
        retry_kwargs={"max_retries": 3},
    )(process_m02_step)

    extraction = layer2.document_extraction
    normalization = layer2.cleaning_normalization
    resolution = layer2.entity_resolution
    if extraction is None or normalization is None or resolution is None:
        raise ValueError("M03-M05 compositions are required for worker registration")

    document_artifacts = (
        ObjectDocumentArtifactStore(object_store, envelope_cipher)
        if production_like
        else LocalDocumentArtifactStore(cast(Path, root) / "m03-public")
    )
    m03_executor = DocumentExtractionExecutor(extraction, extraction_uow, document_artifacts)
    policy_registry = SqlPolicyRegistry(database.session_factory)
    # Development has a conservative checked-in policy set so a fresh local
    # environment can execute M04 end to end. Production-like profiles keep
    # requiring explicitly created and activated SQL policies.
    # Runs of the M01-M05 policy (replays) and runs of the active policy must
    # both resolve their M04 assignments.
    m04_workflow_policies = dict.fromkeys(
        (
            ("thesis-m01-m05-v1", "1.0"),
            ("thesis-m01-m06-v1", "1.0"),
            *(
                ((workflow_policy.policy_id, workflow_policy.version),)
                if workflow_policy is not None
                else ()
            ),
        )
    )
    m04_policy_catalog = (
        policy_registry
        if production_like
        else StaticPolicyCatalog.combine(
            *(
                build_development_policy_catalog(
                    "*", workflow_policy_id=policy_id, workflow_policy_version=version
                )
                for policy_id, version in m04_workflow_policies
            )
        )
    )
    m04_executor = MongoNormalizationExecutor(
        ingestion,
        normalization,
        normalization_uow_factory,
        document_artifacts,
        m04_policy_catalog,
        heartbeat=lambda command: heartbeat_step(command, "L2-M04"),
    )
    m05_executor = EntityResolutionExecutor(
        normalization,
        resolution,
        heartbeat=lambda command: heartbeat_step(command, "L2-M05"),
    )

    def execute_downstream(
        payload: str,
        module: str,
        executor: Callable[[ProcessingStepCommandV1], ProcessingStepStatusV1],
    ) -> dict[str, object]:
        command = ProcessingStepCommandV1.model_validate_json(payload)
        if not command_is_active(command):
            return {
                "state": "IGNORED",
                "module": module,
                "reason_code": "L2-M01-STALE-COMMAND",
                "step_run_id": str(command.context.step_run_id),
            }
        mark_step_running(command, module)
        try:
            status = executor(command)
        except Exception as error:
            error_type = type(error).__name__
            logger.exception(
                "Layer 2 downstream step failed: module=%s run_id=%s step_run_id=%s",
                module,
                command.context.run_id,
                command.context.step_run_id,
                extra={"error_type": error_type},
            )
            rendered = str(error)
            retryable = isinstance(error, (ConnectionError, OSError, DBAPIError, TimeoutError))
            if rendered.startswith(f"{module}-"):
                reason = rendered
            elif error_type in {
                "IntegrityError",
                "OperationalError",
                "InternalError",
                "DatabaseError",
            }:
                reason = f"{module}-PERSISTENCE-FAILED"
            elif error_type in {"ValidationError", "TypeError", "KeyError"}:
                reason = f"{module}-CONTRACT-FAILED"
            elif isinstance(error, OSError):
                reason = f"{module}-ARTIFACT-IO-FAILED"
            else:
                reason = f"{module}-EXECUTION-FAILED"
            status = downstream_failure_status(
                command,
                producer_module=module,
                reason_code=reason,
                retryable=retryable or "TIMEOUT" in reason or "UNAVAILABLE" in reason,
                quarantined=(
                    module == "L2-M03"
                    and reason
                    in {
                        "L2-M03-ENCRYPTED-FILE",
                        "L2-M03-OCR-NOT-AVAILABLE",
                    }
                ),
            )
        apply_status_and_continue(status)
        return {
            "state": status.state,
            "module": module,
            "step_run_id": str(status.step_run_id),
        }

    def process_m03_step(payload: str) -> dict[str, object]:
        return execute_downstream(payload, "L2-M03", m03_executor)

    def process_m04_step(payload: str) -> dict[str, object]:
        return execute_downstream(payload, "L2-M04", m04_executor)

    def process_m05_step(payload: str) -> dict[str, object]:
        return execute_downstream(payload, "L2-M05", m05_executor)

    def seal_embedding_sets_when_cohort_done(payload: str) -> None:
        """After the last M07 step of a run, seal the corpus-level embedding sets.

        BM25 statistics are corpus-wide, so the LEXICAL profile is pinned once
        every document of the cohort has its chunk set.  A failure here never
        fails the (already sealed) step; the operator can rebuild from Layer 5.
        """
        if chunking_runtime is None:
            return
        command = ProcessingStepCommandV1.model_validate_json(payload)
        organization_id = command.context.organization_id
        try:
            with workflow.uow_factory() as uow:
                run = uow.store.get_run(organization_id, command.context.run_id)
                snapshot = (
                    None
                    if run is None
                    else uow.store.get_snapshot(organization_id, run.snapshot_id)
                )
                steps = () if run is None else uow.store.list_steps(organization_id, run.run_id)
            if snapshot is None:
                return
            nodes = {node.node_key: node for node in snapshot.nodes}
            m07 = [
                step
                for step in steps
                if nodes[step.node_key].target_module == "L2-M07"
                and nodes[step.node_key].activation_mode != "DISABLED"
            ]
            if m07 and all(step.state == "SUCCEEDED" for step in m07):
                chunking_runtime.build_embedding_sets(organization_id)
        except Exception:
            logger.exception(
                "L2-M07 embedding set sealing failed: run_id=%s", command.context.run_id
            )

    extended_handlers: dict[str, Callable[[str], object]] = {}
    for module, binding in extended_by_module.items():
        if not extended_readiness[module].ready:
            continue

        def process_extended_step(
            payload: str,
            owner: str = module,
            execute: Callable[[ProcessingStepCommandV1], ProcessingStepStatusV1] = binding.execute,
        ) -> dict[str, object]:
            outcome = execute_downstream(payload, owner, execute)
            if owner == "L2-M07" and outcome.get("state") == "SUCCEEDED":
                seal_embedding_sets_when_cohort_done(payload)
            return outcome

        extended_handlers[module] = process_extended_step

    registered_step_workers = register_layer2_step_workers(
        celery,
        {
            "L2-M03": process_m03_step,
            "L2-M04": process_m04_step,
            "L2-M05": process_m05_step,
            **extended_handlers,
        },
        routes=configured_routes,
    )

    def dispatch_layer2_publications() -> int:
        dispatched = 0
        with database.session_factory() as session:
            events = tuple(
                session.scalars(
                    select(OutboxEventRow)
                    .where(
                        OutboxEventRow.event_type == "layer1.source-manifest.published.v1",
                        OutboxEventRow.state == "PENDING",
                    )
                    .order_by(OutboxEventRow.occurred_at)
                    .limit(100)
                    .with_for_update(skip_locked=True)
                )
            )
            for event in events:
                envelope = event.payload
                celery.send_task(
                    CONSUME_MANIFEST_TASK,
                    args=[json.dumps(envelope, sort_keys=True, separators=(",", ":"))],
                    queue=M01_QUEUE,
                    ignore_result=True,
                )
                event.state = "PUBLISHED"
                event.attempts += 1
                event.leased_until = None
                event.lease_owner = None
                dispatched += 1
            session.commit()
        return dispatched

    celery.task(
        name=LAYER1_LAYER2_OUTBOX_TASK,
        queue=LAYER2_MAINTENANCE_QUEUE,
        acks_late=True,
        ignore_result=True,
    )(dispatch_layer2_publications)

    def recover_layer2_runtime() -> dict[str, int]:
        recovered = 0
        examined = 0
        now = datetime.now(UTC)
        with database.session_factory() as session:
            active_runs = tuple(
                session.execute(
                    select(ProcessingRunRow.organization_id, ProcessingRunRow.run_id)
                    .where(ProcessingRunRow.state.in_(("PLANNED", "RUNNING")))
                    .order_by(ProcessingRunRow.run_id)
                    .limit(1000)
                )
            )
        for organization_id, run_id in active_runs:
            recovered += workflow.recover_leases(organization_id, run_id, now=now)
            workflow.dispatch_ready_steps(organization_id, run_id)
            examined += 1
        deliveries = dispatcher.dispatch()
        publication_anomalies = (
            publication_runtime.operations.reconcile(settings.tenant_id, dry_run=False, limit=200)
            if settings.enable_layer2_recovery_worker
            else ()
        )
        return {
            "examined": examined,
            "recovered": recovered,
            "deliveries": deliveries,
            "publication_anomalies": len(publication_anomalies),
        }

    celery.task(
        name=LAYER2_RECOVERY_TASK,
        queue=LAYER2_MAINTENANCE_QUEUE,
        acks_late=True,
        ignore_result=True,
    )(recover_layer2_runtime)
    if settings.enable_layer2_scheduler:
        celery.conf.beat_schedule = {
            "layer2-runtime-recovery": {
                "task": LAYER2_RECOVERY_TASK,
                "schedule": settings.layer2_recovery_interval_seconds,
                "options": {
                    "queue": LAYER2_MAINTENANCE_QUEUE,
                    "expires": max(1.0, settings.layer2_recovery_interval_seconds * 2),
                },
            },
            "layer1-layer2-outbox-reconciliation": {
                "task": LAYER1_LAYER2_OUTBOX_TASK,
                "schedule": settings.layer2_outbox_interval_seconds,
                "options": {
                    "queue": LAYER2_MAINTENANCE_QUEUE,
                    "expires": max(1.0, settings.layer2_outbox_interval_seconds * 2),
                },
            },
        }

    def dispatch_replay(organization_id: str, run_id: UUID) -> None:
        workflow.dispatch_ready_steps(organization_id, run_id)
        dispatcher.dispatch()

    management = Layer2ManagementFacade(
        workflow,
        celery,
        layer1.management_gateway,
        dispatch_run=dispatch_replay,
        normalization_resolver=(
            layer2.cleaning_normalization.resolve_normalization_batch_reference
            if layer2.cleaning_normalization is not None
            else None
        ),
        normalized_page_reader=(
            layer2.cleaning_normalization.read_normalized_page
            if layer2.cleaning_normalization is not None
            else None
        ),
        upstream_source=UpstreamSourcePreview(ingestion, document_artifacts),
        entity_batch_reader=(
            ReadResolutionPage(layer2.entity_resolution.uow_factory)
            if layer2.entity_resolution is not None
            else None
        ),
        policy_registry=policy_registry,
        resolution_policy_registry=resolution_policy_catalog,
        resolution_runtime=layer2.entity_resolution,
        semantic_runtime=semantic_runtime,
        semantic_registry=semantic_registry,
        semantic_model=semantic_model,
        chunking_runtime=(chunking_runtime if (all_extended_ready or chunking_ready) else None),
        quality_runtime=quality_runtime if all_extended_ready else None,
        runs_cache_ttl_seconds=RUNS_PROJECTION_CACHE_SECONDS,
        source_cache_ttl_seconds=SOURCE_PROJECTION_CACHE_SECONDS,
        read_stale_seconds=READ_VIEW_STALE_SECONDS,
        derived_cache_root=None if production_like else cast(Path, root) / "l5-derived",
        explorer_cache_root=None if production_like else cast(Path, root) / "l5-entity-explorer",
        publication_runtime=publication_runtime,
        environment_profile=settings.profile,
        runtime_status={
            "L2-M01": "AVAILABLE",
            "L2-M02": "AVAILABLE",
            "L2-M03": "AVAILABLE" if "L2-M03" in registered_step_workers else "NOT_REGISTERED",
            "L2-M04": "AVAILABLE" if "L2-M04" in registered_step_workers else "NOT_REGISTERED",
            "L2-M05": "AVAILABLE" if "L2-M05" in registered_step_workers else "NOT_REGISTERED",
            **{
                module: (
                    "READY"
                    if module in registered_step_workers and readiness.ready
                    else readiness.state
                )
                for module, readiness in extended_readiness.items()
            },
        },
        runtime_readiness=extended_readiness,
    )
    return layer2, management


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
            connect_args=transaction_pool_connect_args(runtime_settings),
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
    layer2_quality = None
    m08_manifest_reader = None
    m08_manifest_feed = None
    if layer2 is not None:
        if layer2.publication is None:
            raise ValueError("durable Layer 2 publication runtime is required")

        def m08_uow() -> M08UnitOfWork:
            return cast(M08UnitOfWork, SqlAlchemyUnitOfWork(database.session_factory))

        def final_entries(
            request: Any,
        ) -> tuple[FinalPublicationArtifactV3, ...]:
            with m08_uow() as uow:
                manifest = uow.publication.get_manifest(
                    request.organization_id, request.desired_manifest_ref.id
                )
            if manifest is None or manifest.content_checksum != request.desired_manifest_checksum:
                raise ValueError("final publication manifest binding mismatch")
            return tuple(
                FinalPublicationArtifactV3(
                    entry.staging_catalog_id,
                    entry.artifact_id,
                    entry.version,
                    entry.checksum,
                    entry.size_bytes,
                    entry.retention_class,
                )
                for group in manifest.groups
                if group.applicable
                for entry in group.entries
                if entry.staging_catalog_id is not None
            )

        final_bridge = DurableFinalPublicationBridgeV3(
            layer2.publication.artifacts,
            final_entries,
            environment_kind=(
                "PRODUCTION_LIKE"
                if runtime_settings.profile == "production_like"
                else "DEVELOPMENT"
            ),
        )
        layer2_quality = Layer2QualityRuntime(
            m08_uow,
            publication_bridge=final_bridge,
        )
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
        layer3_graph_status=layer3.graph_status,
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
        layer2_quality=layer2_quality,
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


def _unified_access(runtime: RuntimeContainer) -> tuple[Any, Any | None]:
    """L4-M01 runtime + its safe audit ring; real dependencies only when enabled."""
    settings = runtime.settings
    if not settings.enable_layer4_unified_access_runtime:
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
    return (
        build_unified_access_runtime(
            settings, dependencies=wiring.dependencies, readiness=wiring.readiness
        ),
        wiring.dependencies.audit,
    )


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
    app.state.layer2_quality_runtime = runtime.layer2_quality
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
    # Opt-in server-owned identity for /api/management/v1 (local_token mode).
    app.add_middleware(ManagementIdentityMiddleware, settings=runtime.settings)
    app.include_router(create_management_router())
    if runtime.layer2_quality is not None:
        app.add_middleware(TrustedPrincipalMiddleware, settings=runtime.settings)
        app.include_router(create_layer2_quality_v2_router())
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
            engine = create_engine(
                runtime_settings.operational_database_url(),
                poolclass=NullPool,
                hide_parameters=True,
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
