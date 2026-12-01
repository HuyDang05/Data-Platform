"""L3-M02 side of the M04 head publisher: current projection read + visibility command."""

from collections.abc import Callable
from typing import Literal, Protocol

from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.membership import (
    SqlVisibilityRepository,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    VectorVisibilityCommandV1,
    VectorVisibilityResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    StoreProjectionV1,
    StoreVisibilityOutcomeV1,
    StoreVisibilityRequestV1,
)


class _VisibilityPort(Protocol):
    def apply(self, command: VectorVisibilityCommandV1) -> VectorVisibilityResultV1: ...


class VectorStoreVisibility:
    store_module = "L3-M02"

    def __init__(self, sessions: Callable[[], Session], visibility: _VisibilityPort) -> None:
        self._sessions = sessions
        self._visibility = visibility

    def current(self, organization_id: str, scope_key: str) -> StoreProjectionV1:
        session = self._sessions()
        try:
            projection = SqlVisibilityRepository(session).get_projection(organization_id, scope_key)
        finally:
            session.close()
        if projection is None:
            return StoreProjectionV1(None, None, 0)
        return StoreProjectionV1(
            projection.manifest_id, projection.manifest_version, projection.projection_version
        )

    def apply(self, request: StoreVisibilityRequestV1) -> StoreVisibilityOutcomeV1:
        action: Literal["ACTIVATE_HEAD", "REVOKE_HEAD"] = (
            "ACTIVATE_HEAD" if request.action == "ACTIVATE" else "REVOKE_HEAD"
        )
        result = self._visibility.apply(
            VectorVisibilityCommandV1(
                command_id=request.command_id,
                command_checksum=request.command_checksum,
                organization_id=request.organization_id,
                correlation_id=request.correlation_id,
                action=action,
                scope_key=request.scope_key,
                manifest_id=request.manifest_id,
                manifest_version=request.manifest_version,
                manifest_checksum=request.manifest_checksum,
                receipt_id=request.receipt_id,
                receipt_checksum=request.receipt_checksum,
                expected_previous_manifest_version=request.expected_previous_manifest_version,
                expected_projection_version=request.expected_projection_version,
                issued_at=request.issued_at,
            )
        )
        if result.status == "FAILED":
            error = result.error
            return StoreVisibilityOutcomeV1(
                "FAILED",
                result.projection_version,
                retryable=bool(error and error.retryable),
                safe_error_code=None if error is None else error.code,
            )
        return StoreVisibilityOutcomeV1(result.status, result.projection_version)


__all__ = ["VectorStoreVisibility"]
