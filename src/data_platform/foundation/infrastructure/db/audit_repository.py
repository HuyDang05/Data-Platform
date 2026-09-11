"""SQL adapter exposing append-only audit persistence."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from data_platform.foundation.infrastructure.db.models import AuditEvent
from data_platform.foundation.infrastructure.db.session import DatabaseRuntime


class SqlAuditRepository:
    """Expose insertion only so application code cannot mutate audit history."""

    def __init__(self, database: DatabaseRuntime) -> None:
        self._database = database

    def append(self, event: Mapping[str, object]) -> None:
        with self._database.session() as session:
            session.add(
                AuditEvent(
                    id=event["id"],
                    schema_version=str(event["schema_version"]),
                    actor_id=str(event["actor_id"]),
                    action=str(event["action"]),
                    target_type=str(event["target_type"]),
                    target_id=event["target_id"],
                    environment_id=str(event["environment_id"]),
                    tenant_id=cast(str | None, event["tenant_id"]),
                    correlation_id=event["correlation_id"],
                    result=str(event["result"]),
                    error_code=cast(str | None, event["error_code"]),
                    occurred_at=event["occurred_at"],
                    build_version=str(event["build_version"]),
                )
            )
