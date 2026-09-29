"""Composition root for API and worker process roles."""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

import uvicorn
from celery import Celery
from celery.signals import worker_process_init
from fastapi import FastAPI

from data_platform import __version__
from data_platform.foundation.api.app import create_app
from data_platform.foundation.application.ports.smoke import SmokePublisher
from data_platform.foundation.application.use_cases.audit import AuditCommand, RecordAudit
from data_platform.foundation.application.use_cases.check_migration import CheckMigration
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.application.use_cases.reconcile_smoke import ReconcileExpiredSmokeRuns
from data_platform.foundation.application.use_cases.smoke import GetSmoke, SubmitSmoke
from data_platform.foundation.contracts.health import migration_namespace_matrix
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.db.audit_repository import SqlAuditRepository
from data_platform.foundation.infrastructure.db.migrations import (
    MigrationRunner,
    SqlMigrationHeadReader,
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
    LAYER1_OPERATION_QUEUE,
    LAYER2_INTAKE_QUEUE,
    create_celery_app,
)
from data_platform.foundation.infrastructure.queue.published_asset_sink import (
    CeleryPublishedAssetSink,
)
from data_platform.foundation.infrastructure.queue.smoke_publisher import (
    SMOKE_TASK_NAME,
    BoundedSmokePublisher,
)
from data_platform.foundation.workers.smoke_task import SmokeTaskHandler, register_smoke_task
from data_platform.layer1.api.router import mount_source_registry_routes
from data_platform.layer1.api.v2.router import mount_layer1_v2_routes
from data_platform.layer1.api.v3.router import mount_layer1_v3_routes
from data_platform.layer1.api.v4.router import mount_layer1_v4_routes
from data_platform.layer1.api.v5.router import mount_layer1_v5_routes
from data_platform.layer1.api.v6.router import mount_layer1_v6_routes
from data_platform.layer1.api.v7.router import mount_layer1_v7_routes
from data_platform.layer1.application.ports.connector import ConnectorRegistry
from data_platform.layer1.application.ports.credentials import CredentialResolverRegistry
from data_platform.layer1.application.ports.embedding_index import (
    DisabledEmbeddingIndex,
    EmbeddingIndex,
)
from data_platform.layer1.application.ports.llm_classifier import LlmClassifier
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.claim_review_task import ClaimReviewTask
from data_platform.layer1.application.use_cases.dispatch_publication_outbox import (
    DispatchPublicationOutbox,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.execute_index_document import ExecuteIndexDocument
from data_platform.layer1.application.use_cases.execute_operation import (
    ExecuteCapabilityDiscovery,
    ExecuteDiscovery,
    ExecuteFileDiscovery,
)
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_classification import (
    CancelClassification,
    GetClassificationProposal,
    GetClassificationRun,
)
from data_platform.layer1.application.use_cases.get_decision_package import GetDecisionPackage
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.application.use_cases.ingest_review_task import IngestReviewTask
from data_platform.layer1.application.use_cases.list_review_queue import ListReviewQueue
from data_platform.layer1.application.use_cases.queries import (
    CompareAssetVersionsV3,
    GetDataAsset,
    GetDataAssetV2,
    GetDataAssetV3,
    GetOperationRun,
    GetOperationRunV2,
    GetOperationRunV3,
    GetSource,
    GetSourceV2,
    GetSourceV3,
    ListAssetIssuesV2,
    ListAssetIssuesV3,
    ListAssetVersions,
    ListAssetVersionsV2,
    ListAssetVersionsV3,
    ListDataAssets,
    ListDataAssetsV2,
    ListDataAssetsV3,
    ListSources,
    ListSourcesV2,
    ListSourcesV3,
)
from data_platform.layer1.application.use_cases.reassign_review_task import ReassignReviewTask
from data_platform.layer1.application.use_cases.register_source import RegisterSource
from data_platform.layer1.application.use_cases.retrieve_context import (
    GetContextPackage,
    RetrieveContext,
)
from data_platform.layer1.application.use_cases.retry_publication import RetryPublication
from data_platform.layer1.application.use_cases.start_classification import StartClassification
from data_platform.layer1.application.use_cases.start_index_document import (
    GetDocumentIndexStateV4,
    GetIndexRunV4,
    StartIndexDocument,
)
from data_platform.layer1.application.use_cases.start_operation import (
    StartConnectionTest,
    StartDiscovery,
)
from data_platform.layer1.application.use_cases.submit_review_decision import SubmitReviewDecision
from data_platform.layer1.application.use_cases.update_source import (
    UpdateDiscoveryScope,
    UpdateSourceConfiguration,
)
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v7.processing_plan import (
    ProcessingPlanView,
    processing_plan_view,
)
from data_platform.layer1.domain.chunking import StructureAwareChunker
from data_platform.layer1.domain.source import SourceType
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.db.repository import SqlCatalogRepository
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
from data_platform.layer1.infrastructure.mcp.connector import DirectMcpConnector
from data_platform.layer1.infrastructure.mcp.credentials import LocalMcpCredentialResolver
from data_platform.layer1.infrastructure.mcp.server_definitions import (
    LocalServerDefinitionResolver,
)
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector
from data_platform.layer1.infrastructure.object_store.content import (
    ObjectStoreDocumentContentLoader,
)
from data_platform.layer1.infrastructure.object_store.credentials import (
    LocalObjectStoreCredentialResolver,
)
from data_platform.layer1.infrastructure.openapi.connector import DirectOpenApiConnector
from data_platform.layer1.infrastructure.openapi.credentials import LocalHttpCredentialResolver
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher
from data_platform.layer1.infrastructure.parsers import (
    DocumentParserRegistry,
    DocxParser,
    MarkdownParser,
    PdfTextParser,
)
from data_platform.layer1.infrastructure.postgres.connector import DirectPostgresqlConnector
from data_platform.layer1.infrastructure.postgres.credentials import LocalCredentialResolver
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
    FilePublisherDirectory,
)
from data_platform.layer1.infrastructure.queue.catalog_publish_publisher import (
    CeleryCatalogPublishPublisher,
)
from data_platform.layer1.infrastructure.queue.publisher import (
    OPERATION_TASK_NAME,
    CeleryOperationPublisher,
)
from data_platform.layer1.infrastructure.review.file_directory import FileReviewerDirectory
from data_platform.layer1.infrastructure.review.file_owners import load_controlled_vocabulary
from data_platform.layer1.infrastructure.review.file_policy import FileReviewPolicy
from data_platform.layer1.workers.catalog_publish_task import CatalogPublishTaskHandler
from data_platform.layer1.workers.classify_asset_task import ClassifyAssetTaskHandler
from data_platform.layer1.workers.index_document_task import IndexDocumentTaskHandler
from data_platform.layer1.workers.operation_task import (
    Layer1OperationTaskHandler,
    register_operation_task,
)
from data_platform.layer2.api.v1.router import mount_layer2_v1_routes
from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.application.use_cases.get_quality_report import GetQualityReport
from data_platform.layer2.application.use_cases.get_run import GetRun
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.application.use_cases.process_structured_run import ProcessStructuredRun
from data_platform.layer2.infrastructure.postgres.controlled_access import MemoryControlledAccess
from data_platform.layer2.infrastructure.db.repository import SqlIntakeStore
from data_platform.layer2.infrastructure.intake.file_policy import (
    FileIntakePolicy,
    FileReaderDirectory,
)
from data_platform.layer2.infrastructure.layer1.plan_reader import ViewBackedProcessingPlanReader
from data_platform.layer2.infrastructure.queue.structured_publisher import (
    CeleryStructuredProcessingPublisher,
)
from data_platform.layer2.workers.dispatch_outbox_task import (
    DispatchLayer2OutboxHandler,
    register_dispatch_outbox_task,
)
from data_platform.layer2.workers.intake_task import (
    IntakePublishedAssetHandler,
    register_intake_task,
)
from data_platform.layer2.workers.structured_processing_task import (
    StructuredProcessingHandler,
    register_structured_processing_task,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import Clock, SystemClock
from data_platform.shared.kernel.errors import PlatformError
from data_platform.shared.observability.logging import configure_logging

DEFAULT_SUPPORTED_MIGRATION_HEADS = frozenset({"f000_0001"})


class Layer2IntakeAudit:
    """Map Layer 2 integrity failures onto the platform audit log."""

    def __init__(self, record_audit: RecordAudit, environment_id: str) -> None:
        self._audit = record_audit
        self._environment_id = environment_id

    def record_idempotency_conflict(
        self,
        *,
        tenant_id: str,
        correlation_id: UUID,
        event_id: UUID,
        run_id: UUID | None,
    ) -> None:
        del run_id
        self._audit.execute(
            AuditCommand(
                actor_id="layer2-intake",
                action="layer2.intake.idempotency-conflict",
                target_type="inbox-event",
                environment_id=self._environment_id,
                tenant_id=tenant_id,
                correlation_id=correlation_id,
                result="denied",
                target_id=event_id,
                error_code="L2_IDEMPOTENCY_CONFLICT",
            )
        )


@dataclass(frozen=True, slots=True)
class RuntimeContainer:
    """Concrete process dependencies created only by the composition root."""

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
    register_source: RegisterSource
    list_sources: ListSources
    get_source: GetSource
    list_sources_v2: ListSourcesV2
    get_source_v2: GetSourceV2
    update_source_configuration: UpdateSourceConfiguration
    start_connection_test: StartConnectionTest
    update_discovery_scope: UpdateDiscoveryScope
    start_discovery: StartDiscovery
    get_operation_run: GetOperationRun
    get_operation_run_v2: GetOperationRunV2
    list_assets: ListDataAssets
    get_asset: GetDataAsset
    list_asset_versions: ListAssetVersions
    list_assets_v2: ListDataAssetsV2
    get_asset_v2: GetDataAssetV2
    list_asset_versions_v2: ListAssetVersionsV2
    list_asset_issues_v2: ListAssetIssuesV2
    list_sources_v3: ListSourcesV3
    get_source_v3: GetSourceV3
    get_operation_run_v3: GetOperationRunV3
    cancel_operation: CancelOperation
    list_assets_v3: ListDataAssetsV3
    get_asset_v3: GetDataAssetV3
    list_asset_versions_v3: ListAssetVersionsV3
    compare_asset_versions_v3: CompareAssetVersionsV3
    list_asset_issues_v3: ListAssetIssuesV3
    embedding_index: EmbeddingIndex
    start_index_document: StartIndexDocument
    get_index_run_v4: GetIndexRunV4
    get_document_index_state_v4: GetDocumentIndexStateV4
    retrieve_context: RetrieveContext
    get_context_package: GetContextPackage
    glossary_snapshot: FileGlossarySnapshot
    llm_classifier: LlmClassifier
    start_classification: StartClassification
    get_classification_run_v5: GetClassificationRun
    get_classification_proposal_v5: GetClassificationProposal
    cancel_classification_v5: CancelClassification
    review_policy: FileReviewPolicy
    reviewer_directory: FileReviewerDirectory
    ingest_review_task: IngestReviewTask
    list_review_queue: ListReviewQueue
    claim_review_task: ClaimReviewTask
    reassign_review_task: ReassignReviewTask
    get_decision_package: GetDecisionPackage
    submit_review_decision: SubmitReviewDecision
    enqueue_publication: EnqueuePublication
    get_publication: GetPublication
    get_processing_plan: GetProcessingPlan
    retry_publication: RetryPublication
    execute_publication: ExecutePublication
    external_catalog: FakeCatalog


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
    """Validate configuration and construct all concrete adapters exactly once."""
    configure_logging()
    runtime_settings = settings or EnvironmentConfiguration()
    runtime_clock = clock or SystemClock()
    runtime_build = build or _build_identity_from_environment()
    database = create_database_runtime(runtime_settings)
    celery = create_celery_app(runtime_settings)
    repository = SqlSmokeRepository(database)
    source_repository = SqlCatalogRepository(database.session_factory)
    operation_publisher = CeleryOperationPublisher(celery, runtime_clock)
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
    handler = SmokeTaskHandler(
        repository,
        runtime_clock,
        max_attempts=runtime_settings.max_execution_attempts,
        retention_hours=runtime_settings.result_retention_hours,
        redelivery_after_seconds=runtime_settings.broker_visibility_timeout_seconds,
        audit=record_audit,
    )
    register_smoke_task(
        celery,
        handler,
        task_name=SMOKE_TASK_NAME,
        max_attempts=runtime_settings.max_execution_attempts,
        soft_time_limit=runtime_settings.worker_soft_limit_seconds,
        hard_time_limit=runtime_settings.worker_hard_limit_seconds,
    )
    credential_resolver = LocalCredentialResolver(runtime_settings)
    object_store_credential_resolver = LocalObjectStoreCredentialResolver(runtime_settings)
    http_credential_resolver = LocalHttpCredentialResolver()
    mcp_credential_resolver = LocalMcpCredentialResolver()
    mcp_server_definitions = LocalServerDefinitionResolver()
    source_connector = DirectPostgresqlConnector(runtime_clock)
    object_store_connector = DirectObjectStoreConnector(runtime_clock)
    openapi_connector = DirectOpenApiConnector(runtime_clock, CountingMetadataDocumentFetcher())
    mcp_connector = DirectMcpConnector(runtime_clock, mcp_server_definitions)
    credential_registry = CredentialResolverRegistry(
        {
            SourceType.POSTGRESQL: credential_resolver,
            SourceType.PDF_COLLECTION: object_store_credential_resolver,
            SourceType.REST_API: http_credential_resolver,
            SourceType.MCP: mcp_credential_resolver,
        }
    )
    connector_registry = ConnectorRegistry(
        {
            SourceType.POSTGRESQL: lambda: source_connector,
            SourceType.PDF_COLLECTION: lambda: object_store_connector,
            SourceType.REST_API: lambda: openapi_connector,
            SourceType.MCP: lambda: mcp_connector,
        }
    )
    postgresql_discovery = ExecuteDiscovery(
        source_repository,
        credential_resolver,
        source_connector,
        runtime_clock,
        max_attempts=2,
    )
    pdf_discovery = ExecuteFileDiscovery(
        source_repository,
        object_store_credential_resolver,
        object_store_connector,
        runtime_clock,
        max_attempts=2,
    )
    rest_discovery = ExecuteCapabilityDiscovery(
        source_repository,
        credential_registry,
        openapi_connector,
        runtime_clock,
        max_attempts=2,
    )
    mcp_discovery = ExecuteCapabilityDiscovery(
        source_repository,
        credential_registry,
        mcp_connector,
        runtime_clock,
        max_attempts=2,
    )
    parsers = DocumentParserRegistry((PdfTextParser(), DocxParser(), MarkdownParser()))
    document_loader = ObjectStoreDocumentContentLoader(
        source_repository,
        credential_registry,
        object_store_connector,
    )
    execute_index = ExecuteIndexDocument(
        source_repository,
        document_loader,
        parsers,
        StructureAwareChunker(),
        runtime_clock,
    )
    start_index_document = StartIndexDocument(
        source_repository,
        operation_publisher,
        parsers,
        runtime_clock,
    )
    retrieve_context = RetrieveContext(
        source_repository,
        DisabledEmbeddingIndex(),
        runtime_clock,
    )
    llm_classifier: LlmClassifier = FakeStructuredLlmClassifier()
    review_policy = FileReviewPolicy()
    reviewer_directory = FileReviewerDirectory()
    ingest_review_task = IngestReviewTask(source_repository, review_policy.load(), runtime_clock)
    list_review_queue = ListReviewQueue(source_repository, reviewer_directory)
    claim_review_task = ClaimReviewTask(source_repository, reviewer_directory, runtime_clock)
    reassign_review_task = ReassignReviewTask(source_repository, reviewer_directory, runtime_clock)
    get_decision_package = GetDecisionPackage(source_repository, reviewer_directory)
    submit_review_decision = SubmitReviewDecision(
        source_repository,
        reviewer_directory,
        runtime_clock,
        load_controlled_vocabulary(),
    )
    execute_classification = ExecuteClassification(
        source_repository,
        runtime_clock,
        FileGlossarySnapshot(),
        retrieve_context,
        llm_classifier,
        ingest_review_task,
    )
    start_classification = StartClassification(
        source_repository, operation_publisher, runtime_clock
    )
    get_classification_run_v5 = GetClassificationRun(source_repository)
    get_classification_proposal_v5 = GetClassificationProposal(source_repository)
    cancel_operation = CancelOperation(source_repository, runtime_clock)
    cancel_classification_v5 = CancelClassification(
        cancel_operation,
        source_repository,
        runtime_clock,
    )
    publication_policy = FilePublicationPolicy()
    catalog_mapping = FileCatalogMapping()
    publisher_directory = FilePublisherDirectory()
    external_catalog = FakeCatalog()
    catalog_publish_publisher = CeleryCatalogPublishPublisher(celery)
    execute_publication = ExecutePublication(
        source_repository,
        external_catalog,
        catalog_mapping,
        publication_policy.load(),
        runtime_clock,
    )
    enqueue_publication = EnqueuePublication(
        source_repository,
        catalog_mapping,
        publication_policy.load(),
        publisher_directory,
        catalog_publish_publisher,
        runtime_clock,
    )
    get_publication = GetPublication(source_repository)
    get_processing_plan = GetProcessingPlan(source_repository)
    retry_publication = RetryPublication(
        source_repository,
        catalog_mapping,
        publication_policy.load(),
        publisher_directory,
        catalog_publish_publisher,
        runtime_clock,
    )
    operation_handler = Layer1OperationTaskHandler(
        source_repository,
        credential_registry,
        connector_registry,
        runtime_clock,
        max_attempts=2,
        discovery_executors={
            SourceType.POSTGRESQL: postgresql_discovery,
            SourceType.PDF_COLLECTION: pdf_discovery,
            SourceType.REST_API: rest_discovery,
            SourceType.MCP: mcp_discovery,
        },
        index_document_executor=IndexDocumentTaskHandler(execute_index),
        classify_asset_executor=ClassifyAssetTaskHandler(execute_classification),
        catalog_publish_executor=CatalogPublishTaskHandler(
            execute_publication,
            DispatchPublicationOutbox(source_repository, CeleryPublishedAssetSink(celery)),
        ),
    )
    register_operation_task(
        celery,
        operation_handler,
        task_name=OPERATION_TASK_NAME,
        soft_time_limit=runtime_settings.worker_soft_limit_seconds,
        hard_time_limit=runtime_settings.worker_hard_limit_seconds,
    )

    def fetch_plan_view(tenant_id: str, plan_id: UUID, version: int) -> ProcessingPlanView | None:
        try:
            plan = get_processing_plan.execute(
                plan_id,
                AccessContext(
                    environment_id=runtime_settings.environment_id,
                    tenant_id=tenant_id,
                    actor_id="layer2-intake",
                    correlation_id=uuid4(),
                ),
                version=version,
            )
        except ResourceNotFoundError:
            return None
        return processing_plan_view(plan)

    layer2_store = SqlIntakeStore(database.session_factory)
    layer2_dispatcher = DispatchLayer2Outbox(
        layer2_store,
        CeleryStructuredProcessingPublisher(celery),
        runtime_clock,
    )
    register_intake_task(
        celery,
        IntakePublishedAssetHandler(
            IngestPublishedAsset(
                layer2_store,
                ViewBackedProcessingPlanReader(fetch_plan_view),
                FileIntakePolicy().load(),
                runtime_clock,
                audit=Layer2IntakeAudit(record_audit, runtime_settings.environment_id),
            ),
            dispatcher=layer2_dispatcher,
        ),
        soft_time_limit=runtime_settings.worker_soft_limit_seconds,
        hard_time_limit=runtime_settings.worker_hard_limit_seconds,
    )
    register_dispatch_outbox_task(
        celery,
        DispatchLayer2OutboxHandler(layer2_dispatcher),
        soft_time_limit=runtime_settings.worker_soft_limit_seconds,
        hard_time_limit=runtime_settings.worker_hard_limit_seconds,
    )
    register_structured_processing_task(
        celery,
        StructuredProcessingHandler(
            ProcessStructuredRun(
                layer2_store,
                MemoryControlledAccess(()),
                runtime_clock,
            )
        ),
        soft_time_limit=runtime_settings.worker_soft_limit_seconds,
        hard_time_limit=runtime_settings.worker_hard_limit_seconds,
    )
    migration = CheckMigration(SqlMigrationHeadReader(database.engine), runtime_build)
    health = GetHealth(
        operational_database_probe=OperationalDatabaseProbe(database.engine),
        migration_probe=MigrationCompatibilityProbe(migration),
        broker_probe=RedisPingProbe(
            runtime_settings.broker_url,
            timeout_seconds=runtime_settings.health_check_timeout_seconds,
        ),
        build=runtime_build,
        clock=runtime_clock,
        check_timeout_seconds=runtime_settings.health_check_timeout_seconds,
        overall_timeout_seconds=runtime_settings.health_overall_timeout_seconds,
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
        register_source=RegisterSource(source_repository, runtime_clock),
        list_sources=ListSources(source_repository),
        get_source=GetSource(source_repository),
        list_sources_v2=ListSourcesV2(source_repository),
        get_source_v2=GetSourceV2(source_repository),
        update_source_configuration=UpdateSourceConfiguration(source_repository, runtime_clock),
        start_connection_test=StartConnectionTest(
            source_repository, operation_publisher, runtime_clock
        ),
        update_discovery_scope=UpdateDiscoveryScope(source_repository, runtime_clock),
        start_discovery=StartDiscovery(source_repository, operation_publisher, runtime_clock),
        get_operation_run=GetOperationRun(source_repository),
        get_operation_run_v2=GetOperationRunV2(source_repository),
        list_assets=ListDataAssets(source_repository),
        get_asset=GetDataAsset(source_repository),
        list_asset_versions=ListAssetVersions(source_repository),
        list_assets_v2=ListDataAssetsV2(source_repository),
        get_asset_v2=GetDataAssetV2(source_repository),
        list_asset_versions_v2=ListAssetVersionsV2(source_repository),
        list_asset_issues_v2=ListAssetIssuesV2(source_repository),
        list_sources_v3=ListSourcesV3(source_repository),
        get_source_v3=GetSourceV3(source_repository),
        get_operation_run_v3=GetOperationRunV3(source_repository),
        cancel_operation=cancel_operation,
        list_assets_v3=ListDataAssetsV3(source_repository),
        get_asset_v3=GetDataAssetV3(source_repository),
        list_asset_versions_v3=ListAssetVersionsV3(source_repository),
        compare_asset_versions_v3=CompareAssetVersionsV3(source_repository),
        list_asset_issues_v3=ListAssetIssuesV3(source_repository),
        embedding_index=DisabledEmbeddingIndex(),
        start_index_document=start_index_document,
        get_index_run_v4=GetIndexRunV4(source_repository),
        get_document_index_state_v4=GetDocumentIndexStateV4(source_repository),
        retrieve_context=retrieve_context,
        get_context_package=GetContextPackage(source_repository),
        glossary_snapshot=FileGlossarySnapshot(),
        llm_classifier=llm_classifier,
        start_classification=start_classification,
        get_classification_run_v5=get_classification_run_v5,
        get_classification_proposal_v5=get_classification_proposal_v5,
        cancel_classification_v5=cancel_classification_v5,
        review_policy=review_policy,
        reviewer_directory=reviewer_directory,
        ingest_review_task=ingest_review_task,
        list_review_queue=list_review_queue,
        claim_review_task=claim_review_task,
        reassign_review_task=reassign_review_task,
        get_decision_package=get_decision_package,
        submit_review_decision=submit_review_decision,
        enqueue_publication=enqueue_publication,
        get_publication=get_publication,
        get_processing_plan=get_processing_plan,
        retry_publication=retry_publication,
        execute_publication=execute_publication,
        external_catalog=external_catalog,
    )


def create_api_process(container: RuntimeContainer | None = None) -> FastAPI:
    """Compose an API process shell with deterministic cleanup."""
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
    app.state.external_catalog = runtime.external_catalog
    app.state.publication_policy = FilePublicationPolicy()
    app.state.catalog_mapping = FileCatalogMapping()
    app.state.publisher_directory = FilePublisherDirectory()
    app.state.intake_policy = FileIntakePolicy()
    layer2_store = SqlIntakeStore(runtime.database.session_factory)
    mount_layer2_v1_routes(
        app,
        intake_store=layer2_store,
        readers=FileReaderDirectory(),
        get_run=GetRun(layer2_store),
        get_quality_report=GetQualityReport(layer2_store),
    )
    mount_source_registry_routes(
        app,
        register_source=runtime.register_source,
        list_sources=runtime.list_sources,
        get_source=runtime.get_source,
        update_source_configuration=runtime.update_source_configuration,
        start_connection_test=runtime.start_connection_test,
        update_discovery_scope=runtime.update_discovery_scope,
        start_discovery=runtime.start_discovery,
        get_operation_run=runtime.get_operation_run,
        list_assets=runtime.list_assets,
        get_asset=runtime.get_asset,
        list_asset_versions=runtime.list_asset_versions,
    )
    mount_layer1_v2_routes(
        app,
        register_source=runtime.register_source,
        list_sources=runtime.list_sources_v2,
        get_source=runtime.get_source_v2,
        update_source_configuration=runtime.update_source_configuration,
        update_discovery_scope=runtime.update_discovery_scope,
        start_connection_test=runtime.start_connection_test,
        get_operation_run=runtime.get_operation_run_v2,
        start_discovery=runtime.start_discovery,
        list_assets=runtime.list_assets_v2,
        get_asset=runtime.get_asset_v2,
        list_asset_versions=runtime.list_asset_versions_v2,
        list_asset_issues=runtime.list_asset_issues_v2,
    )
    mount_layer1_v3_routes(
        app,
        register_source=runtime.register_source,
        list_sources=runtime.list_sources_v3,
        get_source=runtime.get_source_v3,
        update_source_configuration=runtime.update_source_configuration,
        update_discovery_scope=runtime.update_discovery_scope,
        start_connection_test=runtime.start_connection_test,
        get_operation_run=runtime.get_operation_run_v3,
        start_discovery=runtime.start_discovery,
        cancel_operation=runtime.cancel_operation,
        list_assets=runtime.list_assets_v3,
        get_asset=runtime.get_asset_v3,
        list_asset_versions=runtime.list_asset_versions_v3,
        compare_asset_versions=runtime.compare_asset_versions_v3,
        list_asset_issues=runtime.list_asset_issues_v3,
    )
    mount_layer1_v4_routes(
        app,
        start_index_document=runtime.start_index_document,
        get_index_run=runtime.get_index_run_v4,
        get_document_index_state=runtime.get_document_index_state_v4,
        retrieve_context=runtime.retrieve_context,
        get_context_package=runtime.get_context_package,
    )
    mount_layer1_v5_routes(
        app,
        start_classification=runtime.start_classification,
        get_classification_run=runtime.get_classification_run_v5,
        get_classification_proposal=runtime.get_classification_proposal_v5,
        cancel_classification=runtime.cancel_classification_v5,
    )
    mount_layer1_v6_routes(
        app,
        ingest_review_task=runtime.ingest_review_task,
        list_review_queue=runtime.list_review_queue,
        claim_review_task=runtime.claim_review_task,
        reassign_review_task=runtime.reassign_review_task,
        get_decision_package=runtime.get_decision_package,
        submit_review_decision=runtime.submit_review_decision,
    )
    mount_layer1_v7_routes(
        app,
        enqueue_publication=runtime.enqueue_publication,
        get_publication=runtime.get_publication,
        get_processing_plan=runtime.get_processing_plan,
        retry_publication=runtime.retry_publication,
    )
    return app


def _argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a data-platform process role")
    parser.add_argument("role", choices=("api", "worker", "migrate", "migration-status"))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Start exactly one API or worker role from the same application image."""
    arguments = _argument_parser().parse_args(argv)
    runtime = build_runtime()
    if arguments.role == "migrate":
        try:
            try:
                result = MigrationRunner(runtime.database.engine).upgrade()
            except PlatformError as error:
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
                return 2
            print(json.dumps(result.as_dict(), sort_keys=True))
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
        runtime.celery.worker_main(
            [
                "worker",
                "--loglevel=INFO",
                f"--queues={FOUNDATION_QUEUE},{LAYER1_OPERATION_QUEUE},{LAYER2_INTAKE_QUEUE}",
            ]
        )
        return 0
    finally:
        worker_process_init.disconnect(reset_database_pool_after_fork)
        runtime.database.close()


if __name__ == "__main__":
    raise SystemExit(main())
