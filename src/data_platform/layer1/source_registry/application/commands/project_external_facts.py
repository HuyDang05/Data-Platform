"""Project versioned M03 observations without changing M01 lifecycle."""

from __future__ import annotations

from data_platform.layer1.contracts.v1.source_events import ReferenceRevokeOutcomeV1
from data_platform.layer1.source_registry.application.ports.persistence import UnitOfWorkFactory
from data_platform.layer1.source_registry.domain.events import (
    HealthProjection,
    RevokeOutcomeProjection,
)
from data_platform.layer1.validation_discovery.contracts.v1 import (
    ObservedHealthV1,
    ReferenceRevokeOutcomeV2,
)


class ProjectExternalFacts:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def health(self, projection: HealthProjection) -> None:
        with self._uow_factory() as uow:
            uow.projections.upsert_health(projection)
            uow.commit()

    def observed_health(self, observation: ObservedHealthV1, *, received_at: object) -> None:
        """Consume the versioned M03 observation without changing M01 lifecycle."""
        from data_platform.layer1.source_registry.domain.enums import ObservedHealth

        if not isinstance(received_at, type(observation.observed_at)):
            raise TypeError("received_at must be a datetime")
        self.health(
            HealthProjection(
                source_id=observation.source_id,
                organization_id=observation.organization_id,
                observed_health=ObservedHealth(observation.status.value),
                upstream_revision=str(observation.upstream_revision),
                observed_at=observation.observed_at,
                received_at=received_at,
            )
        )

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

    def revoke_outcome_v2(self, outcome: ReferenceRevokeOutcomeV2) -> None:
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
