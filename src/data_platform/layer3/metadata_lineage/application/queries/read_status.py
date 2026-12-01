from typing import Literal

from ...ports.audit import Authorizer, require_authorized
from ...ports.persistence import CatalogRepository
from ...public.v1.status import MAX_SYNC_JOBS, StatusQueryV1, StatusResultV1


class ReadStatus:
    def __init__(
        self,
        repository: CatalogRepository,
        authorizer: Authorizer,
        capability: Literal[
            "NOT_CONFIGURED",
            "NOT_MIGRATED",
            "WAITING_FOR_DEPENDENCY",
            "DEGRADED",
            "AVAILABLE",
        ],
        store_health: dict[str, Literal["NOT_CONFIGURED", "UP", "DEGRADED", "DOWN"]],
    ) -> None:
        self._repository = repository
        self._authorizer = authorizer
        self._capability = capability
        self._store_health = store_health

    def execute(self, request: StatusQueryV1) -> StatusResultV1:
        require_authorized(
            self._authorizer,
            request.organization_id,
            request.principal_id,
            request.purpose_code,
            "READ_STATUS",
        )
        queued, retryable, integrity = self._repository.operational_counts(request.organization_id)
        jobs = self._repository.sync_progress(request.organization_id, MAX_SYNC_JOBS)
        return StatusResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            capability=self._capability,
            queue_depth=queued,
            retryable_jobs=retryable,
            integrity_failures=integrity,
            store_health=self._store_health,
            jobs=jobs,
        )


__all__ = ["ReadStatus"]
