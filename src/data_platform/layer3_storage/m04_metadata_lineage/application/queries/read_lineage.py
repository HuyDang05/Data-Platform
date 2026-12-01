from typing import Literal

from ...ports.audit import Authorizer, require_authorized
from ...ports.persistence import CatalogRepository
from ...public.v1.lineage import LineageReadRequestV1, LineageReadResultV1


class ReadLineage:
    def __init__(self, repository: CatalogRepository, authorizer: Authorizer) -> None:
        self._repository = repository
        self._authorizer = authorizer

    def execute(self, request: LineageReadRequestV1) -> LineageReadResultV1:
        require_authorized(
            self._authorizer,
            request.organization_id,
            request.principal_id,
            request.purpose_code,
            "READ_LINEAGE",
        )
        nodes, edges, cursor = self._repository.lineage_page(
            request.organization_id,
            request.anchor_id,
            request.direction,
            request.limit,
            request.cursor,
        )
        missing = tuple(sorted({edge.missing_reason for edge in edges if edge.missing_reason}))
        completeness: Literal["COMPLETE", "PARTIAL", "MISSING"] = (
            "MISSING"
            if any(edge.required and edge.state == "BROKEN" for edge in edges)
            else ("PARTIAL" if missing else "COMPLETE")
        )
        return LineageReadResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            status="OK",
            completeness=completeness,
            nodes=nodes,
            edges=edges,
            missing_links=missing,
            next_cursor=cursor,
        )


__all__ = ["ReadLineage"]
