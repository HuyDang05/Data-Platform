"""Append-only M01 audit persistence."""

from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.domain.events import AuditFact
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    AuditEventRow,
)


class SqlAuditStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, fact: AuditFact) -> None:
        self._session.add(
            AuditEventRow(
                event_id=fact.event_id,
                organization_id=fact.organization_id,
                source_id=fact.source_id,
                principal_id=fact.principal_id,
                action=fact.action,
                result=fact.result,
                before_hash=fact.before_hash,
                after_hash=fact.after_hash,
                reason=fact.reason,
                safe_metadata=dict(fact.safe_metadata),
                request_id=fact.request_id,
                correlation_id=fact.correlation_id,
                occurred_at=fact.occurred_at,
            )
        )
