"""Tenant-scoped management projections over the durable L2-M08 authority."""

from collections.abc import Callable
from typing import Any, cast

from pydantic import TypeAdapter

from data_platform.layer2.quality_review.application.durable_publication import (
    DurablePublicationService,
)
from data_platform.layer2.quality_review.application.durable_review import DurableReviewService
from data_platform.layer2.quality_review.domain.decisions import ReviewDecision
from data_platform.layer2.quality_review.domain.effects import OutcomeEffect
from data_platform.layer2.quality_review.domain.reviews import ReviewTask
from data_platform.layer2.quality_review.ports.persistence import UnitOfWork
from data_platform.layer2.quality_review.ports.publication import Layer3PublicationV3
from data_platform.layer2.quality_review.public.v2 import ReviewOutcomeV2

UnitOfWorkFactory = Callable[[], UnitOfWork]


class Layer2QualityRuntime:
    """Read M08 state through its owner UoW; local dictionaries are test-only."""

    __slots__ = (
        "_publication_service",
        "_review_service",
        "_uow_factory",
        "effects",
        "manifests",
        "reports",
        "tasks",
    )

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory | None = None,
        *,
        test_mode: bool = False,
        publication_bridge: Layer3PublicationV3 | None = None,
    ) -> None:
        if uow_factory is None and not test_mode:
            raise ValueError("durable M08 unit of work is required")
        self._uow_factory = uow_factory
        self._review_service = None if uow_factory is None else DurableReviewService(uow_factory)
        self._publication_service = (
            None
            if uow_factory is None or publication_bridge is None
            else DurablePublicationService(uow_factory, publication_bridge)
        )
        self.reports: dict[tuple[str, str], Any] = {}
        self.tasks: dict[tuple[str, str], Any] = {}
        self.effects: dict[tuple[str, str], Any] = {}
        self.manifests: dict[tuple[str, str], Any] = {}

    @classmethod
    def for_test(cls) -> "Layer2QualityRuntime":
        """Create the explicit read-only process-local projection for isolated tests."""
        return cls(test_mode=True)

    def _service(self) -> DurableReviewService:
        if self._review_service is None:
            raise RuntimeError("durable review commands are unavailable")
        return self._review_service

    def _publication(self) -> DurablePublicationService:
        if self._publication_service is None:
            raise RuntimeError("durable final publication is unavailable")
        return self._publication_service

    @staticmethod
    def project(value: Any) -> dict[str, object]:
        if hasattr(value, "model_dump"):
            return cast(dict[str, object], value.model_dump(mode="json"))
        return cast(
            dict[str, object],
            TypeAdapter(type(value)).dump_python(value, mode="json"),
        )

    def get_report(self, organization_id: str, report_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.reports.get((organization_id, report_id))
        with self._uow_factory() as uow:
            return uow.quality_review.get_report(organization_id, report_id)

    def get_task(self, organization_id: str, task_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.tasks.get((organization_id, task_id))
        with self._uow_factory() as uow:
            return uow.quality_review.get_task(organization_id, task_id)

    def list_tasks(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[ReviewTask, ...]:
        if self._uow_factory is None:
            return tuple(
                value
                for (owner, task_id), value in sorted(self.tasks.items())
                if owner == organization_id and (cursor is None or task_id > cursor)
            )[: min(limit, 100)]
        with self._uow_factory() as uow:
            return uow.quality_review.list_tasks(
                organization_id, cursor=cursor, limit=min(limit, 100)
            )

    def claim(
        self,
        organization_id: str,
        task_id: str,
        claimant: str,
        lease_id: str,
        expected_version: int,
    ) -> ReviewTask:
        return self._service().claim(organization_id, task_id, claimant, lease_id, expected_version)

    def renew(
        self,
        organization_id: str,
        task_id: str,
        claimant: str,
        lease_id: str,
        expected_version: int,
    ) -> ReviewTask:
        return self._service().renew(organization_id, task_id, claimant, lease_id, expected_version)

    def release(
        self,
        organization_id: str,
        task_id: str,
        claimant: str,
        lease_id: str,
        expected_version: int,
    ) -> ReviewTask:
        return self._service().release(
            organization_id, task_id, claimant, lease_id, expected_version
        )

    def submit_decision(
        self,
        organization_id: str,
        *,
        task_id: str,
        decision: ReviewDecision,
        claimant: str,
        lease_id: str,
        expected_version: int,
        expected_target_version: int,
        expected_generation: int,
        input_binding_hash: str,
        outcome: ReviewOutcomeV2 | None = None,
    ) -> tuple[ReviewTask, ReviewDecision, OutcomeEffect]:
        return self._service().submit_decision(
            organization_id,
            task_id=task_id,
            decision=decision,
            claimant=claimant,
            lease_id=lease_id,
            expected_version=expected_version,
            expected_target_version=expected_target_version,
            expected_generation=expected_generation,
            input_binding_hash=input_binding_hash,
            outcome=outcome,
        )

    def get_effect(self, organization_id: str, outcome_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.effects.get((organization_id, outcome_id))
        with self._uow_factory() as uow:
            return uow.quality_review.get_effect(organization_id, outcome_id)

    def get_manifest(self, organization_id: str, manifest_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.manifests.get((organization_id, manifest_id))
        with self._uow_factory() as uow:
            return uow.publication.get_manifest(organization_id, manifest_id)

    def project_manifest(self, organization_id: str, manifest_id: str) -> dict[str, object] | None:
        manifest = self.get_manifest(organization_id, manifest_id)
        if manifest is None:
            return None
        projection = self.project(manifest)
        if self._uow_factory is None:
            projection["receipts"] = []
            return projection
        with self._uow_factory() as uow:
            projection["receipts"] = [
                self.project(receipt)
                for receipt in uow.publication.list_receipts(organization_id, manifest_id)
            ]
        return projection

    def reconcile_publication(
        self,
        organization_id: str,
        publication_key: str,
        *,
        active_generation: int,
        cancelled: bool,
    ) -> Any:
        return self._publication().reconcile(
            organization_id,
            publication_key,
            active_generation=active_generation,
            cancelled=cancelled,
        )

    def revoke_manifest(
        self,
        organization_id: str,
        manifest_id: str,
        *,
        expected_version: int,
        actor_role: str,
        reason_code: str,
        incident_ref: str,
        idempotency_key: str,
    ) -> Any:
        return self._publication().revoke(
            organization_id,
            manifest_id,
            expected_version=expected_version,
            actor_role=actor_role,
            reason_code=reason_code,
            incident_ref=incident_ref,
            idempotency_key=idempotency_key,
        )

    def read_published_binding(self, organization_id: str, manifest_id: str) -> Any | None:
        return self._publication().published_binding(organization_id, manifest_id)

    def capability_snapshot(self) -> dict[str, bool]:
        return {
            "review_commands_ready": self._review_service is not None,
            "publication_commands_ready": self._publication_service is not None,
        }


__all__ = ["Layer2QualityRuntime", "UnitOfWorkFactory"]
