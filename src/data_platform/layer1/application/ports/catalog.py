"""Persistence boundary for the Layer 1 operational catalog."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot
from data_platform.layer1.domain.classification import ClassificationRun
from data_platform.layer1.domain.document_index import (
    DocumentChunk,
    DocumentIndex,
    DocumentRole,
    DocumentVersion,
    IndexSnapshot,
)
from data_platform.layer1.domain.metadata import (
    AssetIssue,
    AssetType,
    CanonicalAssetCandidate,
    DataAsset,
    MetadataVersion,
    ObservationStatus,
    ToolExecutionPolicy,
    ToolRiskClassification,
    ValidationStatus,
)
from data_platform.layer1.domain.operation import OperationRequest, OperationRun, OperationType
from data_platform.layer1.domain.processing_plan import ProcessingPlan
from data_platform.layer1.domain.publication import Publication, PublicationAttempt
from data_platform.layer1.domain.publication_outbox import PublicationOutboxEvent
from data_platform.layer1.domain.publication_states import OutboxState
from data_platform.layer1.domain.review_task import ReviewTask
from data_platform.layer1.domain.scope import DiscoveryScopeLike
from data_platform.layer1.domain.source import RegisteredSource, SourceConfigurationLike

OperationClaimOutcome = Literal[
    "claimed", "missing", "conflict", "duplicate", "terminal", "expired", "exhausted"
]


@dataclass(frozen=True, slots=True)
class OperationClaim:
    outcome: OperationClaimOutcome
    run: OperationRun | None


class CatalogUnitOfWork(Protocol):
    """Tenant-preserving operations available inside one atomic transaction."""

    def add_registration(
        self,
        source: RegisteredSource,
        configuration: SourceConfigurationLike,
        scope: DiscoveryScopeLike,
    ) -> None: ...

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None: ...

    def find_source_by_name(
        self, tenant_id: str, normalized_name: str
    ) -> RegisteredSource | None: ...

    def find_source_by_endpoint(
        self, tenant_id: str, endpoint_fingerprint: str
    ) -> RegisteredSource | None: ...

    def lock_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource | None: ...

    def list_sources(self, tenant_id: str) -> Sequence[RegisteredSource]: ...

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfigurationLike | None: ...

    def get_scope(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> DiscoveryScopeLike | None: ...

    def add_configuration(
        self, source: RegisteredSource, configuration: SourceConfigurationLike
    ) -> None: ...

    def add_scope(self, source: RegisteredSource, scope: DiscoveryScopeLike) -> None: ...

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None: ...

    def add_operation_request(self, request: OperationRequest) -> None: ...

    def get_operation_request(
        self,
        tenant_id: str,
        source_id: UUID,
        operation_type: OperationType,
        idempotency_key: str,
    ) -> OperationRequest | None: ...

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None: ...

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None: ...

    def request_cancel_operation(
        self, tenant_id: str, run_id: UUID, *, now: datetime
    ) -> OperationRun | None: ...

    def record_dispatch(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        confirmed: bool,
        attempts: int,
        now: datetime,
    ) -> OperationRun: ...

    def claim_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        source_id: UUID,
        operation_type: OperationType,
        request_fingerprint: str,
        execution_token: UUID,
        now: datetime,
        max_attempts: int,
    ) -> OperationClaim: ...

    def requeue_operation(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool: ...

    def complete_connection_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool: ...

    def complete_connection_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool: ...

    def publish_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        candidates: Sequence[CanonicalAssetCandidate],
        now: datetime,
    ) -> OperationRun | None: ...

    def complete_discovery_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool: ...

    def complete_discovery_timeout(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        now: datetime,
    ) -> bool: ...

    def complete_discovery_partial(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> OperationRun | None: ...

    def list_assets(
        self,
        tenant_id: str,
        source_id: UUID | None = None,
        asset_type: AssetType | None = None,
        observation_status: ObservationStatus | None = None,
        validation_status: ValidationStatus | None = None,
        tool_risk: ToolRiskClassification | None = None,
        execution_policy: ToolExecutionPolicy | None = None,
    ) -> Sequence[DataAsset]: ...

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None: ...

    def get_current_version(
        self, tenant_id: str, asset_id: UUID, version_id: UUID
    ) -> MetadataVersion | None: ...

    def list_versions(self, tenant_id: str, asset_id: UUID) -> Sequence[MetadataVersion]: ...

    def load_document_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None: ...

    def load_document_index(self, tenant_id: str, asset_id: UUID) -> DocumentIndex | None: ...

    def persist_document_index_artifacts(
        self,
        *,
        index: DocumentIndex,
        version: DocumentVersion,
        snapshot: IndexSnapshot,
        chunks: Sequence[DocumentChunk],
        previous_snapshot_id: UUID | None = None,
    ) -> None: ...

    def load_document_version_by_identity(
        self,
        tenant_id: str,
        document_asset_id: UUID,
        content_checksum: str,
        indexing_policy_version: str,
    ) -> DocumentVersion | None: ...

    def load_index_snapshot(self, tenant_id: str, snapshot_id: UUID) -> IndexSnapshot | None: ...

    def find_active_index_run(
        self, tenant_id: str, request_fingerprint: str
    ) -> OperationRun | None: ...

    def upsert_document_index(self, index: DocumentIndex) -> None: ...

    def find_document_index_by_run(self, tenant_id: str, run_id: UUID) -> DocumentIndex | None: ...

    def list_current_index_snapshot_ids(self, tenant_id: str) -> Sequence[UUID]: ...

    def list_published_index_chunks(
        self,
        tenant_id: str,
        terms: Sequence[str],
    ) -> Sequence[tuple[DocumentChunk, DocumentRole, str]]: ...

    def persist_retrieval_package(
        self,
        *,
        retrieval_id: UUID,
        tenant_id: str,
        principal_id: str,
        target_asset_id: UUID,
        target_asset_version: int,
        retrieval_policy_version: str,
        query_fingerprint: str,
        retrieval_method: str,
        status: str,
        access_filtered_count: int,
        package_id: UUID,
        payload: Mapping[str, object],
        now: datetime,
    ) -> None: ...

    def get_context_package_payload(
        self, tenant_id: str, package_id: UUID
    ) -> Mapping[str, object] | None: ...

    def load_asset_version_number(
        self, tenant_id: str, asset_id: UUID, version_number: int
    ) -> MetadataVersion | None: ...

    def load_classification_run(self, tenant_id: str, run_id: UUID) -> ClassificationRun | None: ...

    def persist_classification_run(self, run: ClassificationRun) -> None: ...

    def persist_rule_signals(
        self,
        tenant_id: str,
        run_id: UUID,
        signals: Sequence[Mapping[str, object]],
    ) -> None: ...

    def persist_semantic_claims(
        self,
        tenant_id: str,
        run_id: UUID,
        claims: Sequence[Mapping[str, object]],
    ) -> None: ...

    def persist_evidence_links(
        self,
        tenant_id: str,
        links: Sequence[Mapping[str, object]],
    ) -> None: ...

    def persist_glossary_candidates(
        self,
        tenant_id: str,
        run_id: UUID,
        candidates: Sequence[Mapping[str, object]],
    ) -> None: ...

    def persist_annotation_proposal(self, proposal: Mapping[str, object]) -> None: ...

    def insert_review_task(self, task: ReviewTask) -> None: ...

    def load_review_task(self, tenant_id: str, task_id: UUID) -> ReviewTask | None: ...

    def list_review_tasks(self, tenant_id: str) -> Sequence[ReviewTask]: ...

    def find_review_task_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> ReviewTask | None: ...

    def find_active_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None: ...

    def find_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None: ...

    def append_review_outbox(
        self,
        *,
        event_type: str,
        tenant_id: str,
        review_task_id: UUID,
        task_version: int,
        payload: Mapping[str, object],
        correlation_id: UUID,
        causation_id: UUID | None,
        occurred_at: datetime,
    ) -> None: ...

    def insert_pending_publication(self, publication: Publication) -> None: ...

    def get_publication(self, tenant_id: str, publication_id: UUID) -> Publication | None: ...

    def find_publication_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> Publication | None: ...

    def append_publication_attempt(
        self, tenant_id: str, publication_id: UUID, attempt: PublicationAttempt
    ) -> None: ...

    def persist_publication(self, publication: Publication) -> None: ...

    def list_publications_for_asset(
        self,
        tenant_id: str,
        asset_id: UUID,
        asset_version: int | None = None,
    ) -> Sequence[Publication]: ...

    def persist_catalog_projection(
        self,
        *,
        publication_id: UUID,
        projection: object,
    ) -> None: ...

    def persist_catalog_reference(
        self,
        *,
        tenant_id: str,
        publication_id: UUID,
        external_id: str,
        catalog_kind: str,
        catalog_fqn: str,
        external_version: str,
        etag: str,
        published_at: datetime,
    ) -> None: ...

    def get_catalog_reference_by_fqn(
        self, tenant_id: str, catalog_fqn: str
    ) -> Mapping[str, object] | None: ...

    def persist_processing_plan(self, plan: ProcessingPlan, *, publication_id: UUID) -> None: ...

    def get_processing_plan(
        self, tenant_id: str, plan_id: UUID, version: int | None = None
    ) -> ProcessingPlan | None: ...

    def list_processing_plans_for_asset(
        self, tenant_id: str, asset_id: UUID
    ) -> Sequence[ProcessingPlan]: ...

    def append_publication_outbox(
        self,
        *,
        event_type: str,
        tenant_id: str,
        publication_id: UUID,
        payload: Mapping[str, object],
        correlation_id: UUID,
        occurred_at: datetime,
    ) -> None: ...

    def list_publication_outbox(
        self,
        tenant_id: str,
        publication_id: UUID,
        *,
        states: Sequence[OutboxState] | None = None,
    ) -> Sequence[PublicationOutboxEvent]: ...

    def claim_publication_outbox(self, event_id: UUID) -> PublicationOutboxEvent: ...

    def mark_publication_outbox_sent(self, event_id: UUID) -> PublicationOutboxEvent: ...

    def mark_publication_outbox_failed(self, event_id: UUID) -> PublicationOutboxEvent: ...

    def persist_reconciliation_report(
        self,
        *,
        tenant_id: str,
        publication_id: UUID,
        result: str,
        internal_version: int,
        external_version: str | None,
        etag_stored: str | None,
        etag_seen: str | None,
        field_diff: Mapping[str, object],
        created_at: datetime,
    ) -> None: ...

    def persist_review_task(self, task: ReviewTask, *, expected_version: int) -> ReviewTask: ...

    def insert_review_assignment(
        self,
        *,
        tenant_id: str,
        task_id: UUID,
        actor_id: str,
        from_actor_id: str | None,
        to_actor_id: str | None,
        action: str,
        reason: str | None,
        task_version_after: int,
        occurred_at: datetime,
    ) -> None: ...

    def list_review_assignments(
        self, tenant_id: str, task_id: UUID
    ) -> Sequence[Mapping[str, object]]: ...

    def find_review_decision_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> Mapping[str, object] | None: ...

    def insert_review_decision(self, payload: Mapping[str, object]) -> None: ...

    def insert_review_vote(self, payload: Mapping[str, object]) -> None: ...

    def persist_verified_annotations(self, annotations: Sequence[Mapping[str, object]]) -> None: ...

    def mark_verified_annotations_stale(
        self,
        tenant_id: str,
        asset_id: UUID,
        asset_version: int,
        field_paths: Sequence[str],
    ) -> None: ...

    def insert_field_correction(self, payload: Mapping[str, object]) -> None: ...

    def insert_reverification_link(self, payload: Mapping[str, object]) -> None: ...

    def find_latest_review_decision_for_task(
        self, tenant_id: str, task_id: UUID
    ) -> Mapping[str, object] | None: ...

    def insert_publish_eligibility(self, payload: Mapping[str, object]) -> None: ...

    def insert_feedback_record(self, payload: Mapping[str, object]) -> None: ...

    def record_review_audit(self, payload: Mapping[str, object]) -> None: ...

    def persist_safety_decision(self, decision: Mapping[str, object]) -> None: ...

    def persist_conflict_reports(
        self,
        tenant_id: str,
        run_id: UUID,
        reports: Sequence[Mapping[str, object]],
    ) -> None: ...

    def list_verified_annotations(
        self, tenant_id: str, asset_id: UUID, asset_version: int
    ) -> Sequence[Mapping[str, object]]: ...

    def list_conflict_reports(
        self, tenant_id: str, run_id: UUID
    ) -> Sequence[Mapping[str, object]]: ...

    def load_annotation_proposal(
        self, tenant_id: str, run_id: UUID
    ) -> Mapping[str, object] | None: ...

    def load_safety_decision(self, tenant_id: str, run_id: UUID) -> Mapping[str, object] | None: ...

    def list_semantic_claims(
        self, tenant_id: str, run_id: UUID
    ) -> Sequence[Mapping[str, object]]: ...

    def list_evidence_links(
        self, tenant_id: str, run_id: UUID
    ) -> Sequence[Mapping[str, object]]: ...

    def complete_classify_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool: ...

    def complete_classify_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool: ...

    def complete_index_success(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
    ) -> bool: ...

    def complete_index_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool: ...


class CatalogRepository(Protocol):
    """Create explicit transactions; callers never receive a framework session."""

    def transaction(self) -> AbstractContextManager[CatalogUnitOfWork]: ...


class F002CatalogUnitOfWork(CatalogUnitOfWork, Protocol):
    """PDF catalog capabilities layered onto the compatible F001 transaction port."""

    def add_asset_issues(self, issues: Sequence[AssetIssue]) -> None: ...

    def publish_file_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        snapshot: CompleteDiscoverySnapshot,
        now: datetime,
    ) -> OperationRun | None: ...

    def list_asset_issues(
        self,
        tenant_id: str,
        *,
        source_id: UUID | None = None,
        run_id: UUID | None = None,
        asset_id: UUID | None = None,
    ) -> Sequence[AssetIssue]: ...


class F002CatalogRepository(Protocol):
    def transaction(self) -> AbstractContextManager[F002CatalogUnitOfWork]: ...


class F003CatalogUnitOfWork(F002CatalogUnitOfWork, Protocol):
    """Shared catalog publication for complete REST and MCP snapshots."""

    def publish_complete_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        snapshot: CompleteDiscoverySnapshot,
        now: datetime,
    ) -> OperationRun | None: ...


class F003CatalogRepository(Protocol):
    def transaction(self) -> AbstractContextManager[F003CatalogUnitOfWork]: ...
