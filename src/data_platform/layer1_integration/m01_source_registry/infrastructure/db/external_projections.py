"""Idempotent non-authoritative M03 projection persistence."""

from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.domain.events import (
    HealthProjection,
    RevokeOutcomeProjection,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    HealthProjectionRow,
)


class SqlExternalProjectionStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def upsert_health(self, projection: HealthProjection) -> None:
        row = self._session.get(HealthProjectionRow, projection.source_id)
        if row is None:
            self._session.add(
                HealthProjectionRow(
                    source_id=projection.source_id,
                    organization_id=projection.organization_id,
                    observed_health=projection.observed_health.value,
                    upstream_revision=projection.upstream_revision,
                    observed_at=projection.observed_at,
                    received_at=projection.received_at,
                )
            )
            return
        if projection.upstream_revision > row.upstream_revision:
            row.observed_health = projection.observed_health.value
            row.upstream_revision = projection.upstream_revision
            row.observed_at = projection.observed_at
            row.received_at = projection.received_at

    def upsert_revoke_outcome(self, projection: RevokeOutcomeProjection) -> None:
        row = self._session.get(HealthProjectionRow, projection.source_id)
        if row is None:
            return
        if row.revoke_occurred_at is None or projection.occurred_at >= row.revoke_occurred_at:
            row.revoke_outcome_id = projection.outcome_id
            row.revoke_intent_id = projection.intent_id
            row.revoke_status = projection.status
            row.revoke_correlation_id = projection.correlation_id
            row.revoke_occurred_at = projection.occurred_at
