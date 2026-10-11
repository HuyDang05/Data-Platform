"""Project versioned M03 observations without changing M01 lifecycle."""

from __future__ import annotations

from data_platform.layer1.contracts.v1.source_events import ReferenceRevokeOutcomeV1
from data_platform.layer1.source_registry.application.ports.persistence import UnitOfWorkFactory
from data_platform.layer1.source_registry.domain.events import (
    HealthProjection,
    RevokeOutcomeProjection,
)


class ProjectExternalFacts:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def health(self, projection: HealthProjection) -> None:
        with self._uow_factory() as uow:
            uow.projections.upsert_health(projection)
            uow.commit()

    def revoke_outcome(self, outcome: ReferenceRevokeOutcomeV1) -> None:
        with self._uow_factory() as uow:
            uow.projections.upsert_revoke_outcome(
                RevokeOutcomeProjection(
                    outcome_id=outcome.outcome_id,
                    intent_id=outcome.intent_id,
                    source_id=outcome.source_id,
                    status=outcome.status,
                    correlation_id=outcome.correlation_id,
                    occurred_at=outcome.occurred_at,
                )
            )
            uow.commit()
