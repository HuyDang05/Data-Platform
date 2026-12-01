"""Application-owned graph storage ports."""

from typing import Any, Protocol

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.read import (
    GraphReadRequestV1,
    GraphReadResultV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.visibility import (
    GraphVisibilityCommandV1,
    GraphVisibilityResultV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphPageReceiptV1,
    GraphWritePageV1,
    GraphWriteResultV1,
)


class GraphRepository(Protocol):
    def write_page(self, page: GraphWritePageV1) -> GraphWriteResultV1: ...

    def read_receipt(
        self, organization_id: str, route_id: str, page_key: str
    ) -> GraphPageReceiptV1 | None: ...

    def apply_visibility(self, command: GraphVisibilityCommandV1) -> GraphVisibilityResultV1: ...

    def current_projection(self, organization_id: str, scope_key: str) -> Any:
        """The scope's current projection: manifest_id, manifest_version, projection_version."""
        ...

    def read(self, request: GraphReadRequestV1) -> GraphReadResultV1: ...


class GraphMigrationPort(Protocol):
    def current_version(self) -> str | None: ...

    def migrate(self) -> tuple[str, ...]: ...


__all__ = ["GraphMigrationPort", "GraphRepository"]
