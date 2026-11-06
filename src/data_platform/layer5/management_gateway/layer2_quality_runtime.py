"""Tenant-scoped management projections over the public L2-M08 surface."""

from dataclasses import dataclass, field
from typing import TypeVar

from data_platform.layer2.contracts.v1.common import StrictContract
from data_platform.layer2.quality_review.public.v1 import (
    ArtifactManifestV1,
    QualityReportV1,
    ReviewEffectV1,
    ReviewTaskV1,
)

Projection = TypeVar("Projection", bound=StrictContract)


@dataclass(slots=True)
class Layer2QualityRuntime:
    """Composition-owned projection store; writes remain in M08 application services."""

    reports: dict[tuple[str, str], QualityReportV1] = field(default_factory=dict)
    tasks: dict[tuple[str, str], ReviewTaskV1] = field(default_factory=dict)
    effects: dict[tuple[str, str], ReviewEffectV1] = field(default_factory=dict)
    manifests: dict[tuple[str, str], ArtifactManifestV1] = field(default_factory=dict)

    @staticmethod
    def project(value: Projection) -> dict[str, object]:
        return value.model_dump(mode="json")

    def get_report(self, organization_id: str, report_id: str) -> QualityReportV1 | None:
        return self.reports.get((organization_id, report_id))

    def get_task(self, organization_id: str, task_id: str) -> ReviewTaskV1 | None:
        return self.tasks.get((organization_id, task_id))

    def get_effect(self, organization_id: str, outcome_id: str) -> ReviewEffectV1 | None:
        return self.effects.get((organization_id, outcome_id))

    def get_manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifestV1 | None:
        return self.manifests.get((organization_id, manifest_id))


__all__ = ["Layer2QualityRuntime"]
