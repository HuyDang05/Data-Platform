from contextlib import AbstractContextManager
from typing import Protocol

from data_platform.layer2.quality_review.domain.effects import OutcomeEffect
from data_platform.layer2.quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2.quality_review.domain.reviews import ReviewTask
from data_platform.layer2.quality_review.domain.wait_sets import WaitSet


class QualityReviewRepository(Protocol):
    def get_task(self, organization_id: str, task_id: str) -> ReviewTask | None: ...
    def save_task(self, organization_id: str, task: ReviewTask) -> None: ...
    def get_effect(self, organization_id: str, outcome_id: str) -> OutcomeEffect | None: ...
    def save_effect(self, organization_id: str, effect: OutcomeEffect) -> None: ...
    def save_wait_set(self, organization_id: str, wait_set: WaitSet) -> None: ...


class PublicationRepository(Protocol):
    def save_manifest(self, manifest: ArtifactManifest) -> None: ...
    def get_manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifest | None: ...


class UnitOfWork(AbstractContextManager["UnitOfWork"], Protocol):
    quality_review: QualityReviewRepository
    publication: PublicationRepository

    def commit(self) -> None: ...


__all__ = ["PublicationRepository", "QualityReviewRepository", "UnitOfWork"]
