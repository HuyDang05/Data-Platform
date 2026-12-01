"""L3-M03 side of the M04 head publisher: current projection read + visibility command."""

from typing import Literal

from data_platform.layer3_storage.m03_knowledge_graph.ports.graph import GraphRepository
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.visibility import (
    GraphVisibilityCommandV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    StoreProjectionV1,
    StoreVisibilityOutcomeV1,
    StoreVisibilityRequestV1,
)


class GraphStoreVisibility:
    store_module = "L3-M03"

    def __init__(self, repository: GraphRepository) -> None:
        self._repository = repository

    def current(self, organization_id: str, scope_key: str) -> StoreProjectionV1:
        projection = self._repository.current_projection(organization_id, scope_key)
        return StoreProjectionV1(
            projection.manifest_id, projection.manifest_version, projection.projection_version
        )

    def apply(self, request: StoreVisibilityRequestV1) -> StoreVisibilityOutcomeV1:
        action: Literal["ACTIVATE", "REVOKE"] = request.action
        result = self._repository.apply_visibility(
            GraphVisibilityCommandV1(
                organization_id=request.organization_id,
                command_id=request.command_id,
                command_checksum=request.command_checksum,
                action=action,
                scope_key=request.scope_key,
                manifest_id=request.manifest_id,
                manifest_version=request.manifest_version,
                manifest_checksum=request.manifest_checksum,
                completed_receipt_id=request.receipt_id,
                completed_receipt_checksum=request.receipt_checksum,
                expected_previous_manifest_version=request.expected_previous_manifest_version,
                expected_projection_version=request.expected_projection_version,
            )
        )
        if result.status in {"STALE", "REJECTED"}:
            error = result.error
            return StoreVisibilityOutcomeV1(
                "FAILED",
                result.projection_version,
                retryable=bool(error and error.retryable),
                safe_error_code=None if error is None else f"L3-M03-{error.code}"[:128],
            )
        status: Literal["APPLIED", "UNCHANGED"] = (
            "APPLIED" if result.status == "APPLIED" else "UNCHANGED"
        )
        return StoreVisibilityOutcomeV1(status, result.projection_version)


__all__ = ["GraphStoreVisibility"]
