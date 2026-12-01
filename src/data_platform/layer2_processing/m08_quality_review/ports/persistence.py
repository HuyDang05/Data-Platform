from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from data_platform.layer2_processing.m08_quality_review.domain.decisions import ReviewDecision
from data_platform.layer2_processing.m08_quality_review.domain.effects import OutcomeEffect
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import ManifestHead
from data_platform.layer2_processing.m08_quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2_processing.m08_quality_review.domain.publication import (
    DurableReceipt,
    PublicationIntent,
)
from data_platform.layer2_processing.m08_quality_review.domain.retention import RetentionPin
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.domain.rework import ReworkLineage
from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet


@dataclass(frozen=True, slots=True)
class OutboxRecord:
    event_id: str
    aggregate_id: str
    event_type: str
    payload_ref: str
    state: str = "PENDING"
    revision: int = 0
    payload: dict[str, Any] | None = None


class QualityReviewRepository(Protocol):
    def get_task(self, organization_id: str, task_id: str) -> ReviewTask | None: ...
    def list_tasks(
        self,
        organization_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[ReviewTask, ...]: ...
    def save_task(
        self, organization_id: str, task: ReviewTask, *, expected_version: int | None = None
    ) -> None: ...
    def get_decision(self, organization_id: str, decision_id: str) -> ReviewDecision | None: ...
    def add_decision(self, organization_id: str, decision: ReviewDecision) -> None: ...
    def get_effect(self, organization_id: str, outcome_id: str) -> OutcomeEffect | None: ...
    def save_effect(self, organization_id: str, effect: OutcomeEffect) -> None: ...
    def get_wait_set(self, organization_id: str, wait_set_id: str) -> WaitSet | None: ...
    def save_wait_set(
        self, organization_id: str, wait_set: WaitSet, *, expected_version: int | None = None
    ) -> None: ...
    def get_report(self, organization_id: str, report_id: str) -> Any | None: ...
    def save_report(self, organization_id: str, report_id: str, report: Any) -> None: ...
    def get_rework_lineage(
        self, organization_id: str, root_target_id: str
    ) -> ReworkLineage | None: ...
    def save_rework_lineage(
        self,
        organization_id: str,
        lineage: ReworkLineage,
        *,
        expected_cycles: int | None = None,
    ) -> None: ...


class PublicationRepository(Protocol):
    def save_manifest(self, manifest: ArtifactManifest) -> None: ...
    def get_manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifest | None: ...
    def list_manifest_page(
        self,
        organization_id: str,
        *,
        after: tuple[str, str] | None,
        states: tuple[str, ...],
        limit: int,
    ) -> tuple[tuple[str, ArtifactManifest], ...]:
        """Keyset page ordered by (position, manifest_id); position is an opaque sort key."""
        ...

    def manifest_states(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, str]]:
        """manifest_id → (version, lifecycle) from row columns only (no payload decode)."""
        ...

    def get_intent(
        self, organization_id: str, publication_key: str
    ) -> PublicationIntent | None: ...
    def save_intent(self, organization_id: str, intent: PublicationIntent) -> None: ...
    def get_head(self, organization_id: str, scope_key: str) -> ManifestHead | None: ...
    def save_head(self, head: ManifestHead, *, expected_revision: int | None = None) -> None: ...
    def add_receipt(self, receipt: DurableReceipt) -> None: ...
    def list_receipts(
        self, organization_id: str, publication_key: str, *, limit: int = 500
    ) -> tuple[DurableReceipt, ...]: ...
    def save_retention_pin(self, organization_id: str, pin: RetentionPin) -> None: ...
    def list_retention_pins(
        self, organization_id: str, *, limit: int = 500
    ) -> tuple[RetentionPin, ...]: ...


class MessagingRepository(Protocol):
    def add_inbox(self, organization_id: str, message_id: str, payload_digest: str) -> bool: ...
    def add_outbox(self, organization_id: str, record: Any) -> None: ...
    def list_pending(self, organization_id: str, *, limit: int = 100) -> tuple[Any, ...]: ...
    def mark_published(self, organization_id: str, event_id: str) -> None: ...


class UnitOfWork(AbstractContextManager["UnitOfWork"], Protocol):
    quality_review: QualityReviewRepository
    publication: PublicationRepository
    messaging: MessagingRepository

    def db_now(self) -> datetime: ...
    def commit(self) -> None: ...


__all__ = [
    "MessagingRepository",
    "OutboxRecord",
    "PublicationRepository",
    "QualityReviewRepository",
    "UnitOfWork",
]
