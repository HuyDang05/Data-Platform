"""Neo4j and deterministic in-memory graph repositories."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any

from neo4j import ManagedTransaction

from data_platform.layer3.knowledge_graph.domain.integrity import classify_replay, graph_root
from data_platform.layer3.knowledge_graph.public.v1.common import SafeErrorV1
from data_platform.layer3.knowledge_graph.public.v1.read import (
    GraphEdgeV1,
    GraphNodeV1,
    GraphPathV1,
    GraphReadRequestV1,
    GraphReadResultV1,
)
from data_platform.layer3.knowledge_graph.public.v1.visibility import (
    GraphVisibilityCommandV1,
    GraphVisibilityResultV1,
)
from data_platform.layer3.knowledge_graph.public.v1.write import (
    GraphPageReceiptV1,
    GraphWritePageV1,
    GraphWriteResultV1,
)

from .driver import Neo4jRuntime
from .queries import (
    READ_PAGE_RECEIPT,
    UPSERT_ENTITY,
    UPSERT_MANIFEST,
    UPSERT_MEMBERSHIP,
    UPSERT_RELATION,
    WRITE_PAGE_RECEIPT,
)


@dataclass(slots=True)
class _Projection:
    version: int = 0
    manifest_version: int | None = None
    checksum: str | None = None
    revoked: bool = False


class InMemoryGraphRepository:
    """Correctness twin for unit/failure lanes; never CP05 real-target evidence."""

    def __init__(self) -> None:
        self.pages: dict[tuple[str, str, str], tuple[GraphWritePageV1, GraphPageReceiptV1]] = {}
        self.entities: dict[tuple[str, str], Any] = {}
        self.relations: dict[tuple[str, str], Any] = {}
        self.projections: dict[tuple[str, str], _Projection] = {}
        self.commands: dict[tuple[str, str], tuple[str, GraphVisibilityResultV1]] = {}

    def write_page(self, page: GraphWritePageV1) -> GraphWriteResultV1:
        key = (page.organization_id, page.route_id, page.page_key)
        existing = self.pages.get(key)
        decision = classify_replay(
            existing[0].page_checksum if existing else None, page.page_checksum
        )
        if decision.value == "CONFLICT":
            return GraphWriteResultV1(
                status="CONFLICT",
                error=SafeErrorV1(
                    code="PAGE_CHECKSUM_CONFLICT",
                    retryable=False,
                    safe_message="page identity already has a different checksum",
                ),
            )
        if existing is not None:
            old = existing[1]
            return GraphWriteResultV1(
                status="UNCHANGED",
                receipt=old.model_copy(update={"unchanged_count": old.accepted_count}),
            )
        for entity in page.entities:
            stable_key = (page.organization_id, entity.stable_id)
            old_entity = self.entities.get(stable_key)
            if old_entity is not None and old_entity.entity_type != entity.entity_type:
                return GraphWriteResultV1(
                    status="CONFLICT",
                    error=SafeErrorV1(
                        code="ENTITY_TYPE_CONFLICT",
                        retryable=False,
                        safe_message="stable entity type is immutable",
                    ),
                )
        count = len(page.entities) + len(page.relations) + len(page.semantic_bindings)
        root = graph_root(page.model_dump(mode="json"))
        receipt = GraphPageReceiptV1(
            organization_id=page.organization_id,
            route_id=page.route_id,
            page_key=page.page_key,
            page_checksum=page.page_checksum,
            graph_root=root,
            accepted_count=count,
            inserted_count=count,
            unchanged_count=0,
        )
        for entity in page.entities:
            self.entities[(page.organization_id, entity.stable_id)] = entity
        for relation in page.relations:
            self.relations[(page.organization_id, relation.relation_id)] = relation
        self.pages[key] = (page, receipt)
        return GraphWriteResultV1(status="INSERTED", receipt=receipt)

    def read_receipt(
        self, organization_id: str, route_id: str, page_key: str
    ) -> GraphPageReceiptV1 | None:
        value = self.pages.get((organization_id, route_id, page_key))
        return value[1] if value else None

    def apply_visibility(self, command: GraphVisibilityCommandV1) -> GraphVisibilityResultV1:
        command_key = (command.organization_id, command.command_id)
        previous_command = self.commands.get(command_key)
        if previous_command is not None:
            if previous_command[0] != command.command_checksum:
                return GraphVisibilityResultV1(
                    status="REJECTED",
                    projection_version=previous_command[1].projection_version,
                    changed_membership_count=0,
                    error=SafeErrorV1(
                        code="COMMAND_CHECKSUM_CONFLICT",
                        retryable=False,
                        safe_message="visibility command checksum differs",
                    ),
                )
            return previous_command[1].model_copy(update={"status": "UNCHANGED"})
        projection = self.projections.setdefault(
            (command.organization_id, command.scope_key), _Projection()
        )
        if (
            projection.version != command.expected_projection_version
            or projection.manifest_version != command.expected_previous_manifest_version
        ):
            return GraphVisibilityResultV1(
                status="STALE",
                projection_version=projection.version,
                changed_membership_count=0,
                error=SafeErrorV1(
                    code="STALE_PROJECTION",
                    retryable=True,
                    safe_message="graph visibility projection is stale",
                ),
            )
        if (
            projection.manifest_version is not None
            and command.manifest_version < projection.manifest_version
        ):
            return GraphVisibilityResultV1(
                status="STALE",
                projection_version=projection.version,
                changed_membership_count=0,
                error=SafeErrorV1(
                    code="MANIFEST_REGRESSION",
                    retryable=False,
                    safe_message="manifest version cannot regress",
                ),
            )
        projection.version += 1
        projection.manifest_version = command.manifest_version
        projection.checksum = command.manifest_checksum
        projection.revoked = command.action == "REVOKE"
        result = GraphVisibilityResultV1(
            status="APPLIED", projection_version=projection.version, changed_membership_count=1
        )
        self.commands[command_key] = (command.command_checksum, result)
        return result

    def read(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        projection = self.projections.get((request.organization_id, request.selector.scope_key))
        if request.selector.mode == "CURRENT" and (
            projection is None
            or projection.revoked
            or projection.checksum != request.selector.current_token
        ):
            return GraphReadResultV1(
                status="NOT_READY",
                error=SafeErrorV1(
                    code="VISIBILITY_LAG",
                    retryable=True,
                    safe_message="graph current projection is not ready",
                ),
            )
        edges = [
            value
            for (org, _), value in self.relations.items()
            if org == request.organization_id
            and (not request.relation_types or value.relation_type in request.relation_types)
        ]
        adjacency: dict[str, list[Any]] = defaultdict(list)
        for edge in edges:
            adjacency[edge.source_stable_id].append(edge)
            adjacency[edge.target_stable_id].append(edge)
        if request.query == "NEIGHBORS":
            selected = sorted(
                adjacency.get(request.anchor_stable_id, []), key=lambda item: item.relation_id
            )
            return self._project_edges(request, selected[: request.limit])
        return self._find_paths(request, adjacency)

    def _project_edges(self, request: GraphReadRequestV1, edges: list[Any]) -> GraphReadResultV1:
        node_ids = {request.anchor_stable_id}
        projected_edges: list[GraphEdgeV1] = []
        for edge in edges:
            node_ids.update((edge.source_stable_id, edge.target_stable_id))
            projected_edges.append(self._edge(edge))
        nodes = tuple(
            self._node(request.organization_id, stable_id) for stable_id in sorted(node_ids)
        )
        return GraphReadResultV1(status="READY", nodes=nodes, edges=tuple(projected_edges))

    def _find_paths(
        self, request: GraphReadRequestV1, adjacency: dict[str, list[Any]]
    ) -> GraphReadResultV1:
        target = request.target_stable_id
        queue: deque[tuple[str, tuple[str, ...], tuple[Any, ...]]] = deque(
            [(request.anchor_stable_id, (request.anchor_stable_id,), ())]
        )
        found: list[GraphPathV1] = []
        while queue and len(found) < request.limit:
            current, node_ids, path_edges = queue.popleft()
            if len(path_edges) >= request.max_depth:
                continue
            for edge in sorted(adjacency.get(current, []), key=lambda item: item.relation_id):
                neighbor = (
                    edge.target_stable_id
                    if edge.source_stable_id == current
                    else edge.source_stable_id
                )
                if neighbor in node_ids:
                    continue
                next_nodes = (*node_ids, neighbor)
                next_edges = (*path_edges, edge)
                if neighbor == target:
                    found.append(
                        GraphPathV1(
                            nodes=tuple(
                                self._node(request.organization_id, value) for value in next_nodes
                            ),
                            edges=tuple(self._edge(value) for value in next_edges),
                        )
                    )
                else:
                    queue.append((neighbor, next_nodes, next_edges))
        return GraphReadResultV1(status="READY", paths=tuple(found))

    def _node(self, organization_id: str, stable_id: str) -> GraphNodeV1:
        entity = self.entities[(organization_id, stable_id)]
        return GraphNodeV1(
            stable_id=stable_id,
            entity_type=entity.entity_type,
            snapshot_checksum=entity.snapshot_checksum,
            artifact_id="materialized",
            artifact_checksum=entity.materialized_checksum,
            membership_state="CURRENT",
            evidence_reference_ids=entity.evidence.reference_ids,
        )

    @staticmethod
    def _edge(value: Any) -> GraphEdgeV1:
        return GraphEdgeV1(
            relation_id=value.relation_id,
            relation_type=value.relation_type,
            relation_version=value.relation_version,
            relation_checksum=value.relation_checksum,
            source_stable_id=value.source_stable_id,
            source_type=value.source_type,
            target_stable_id=value.target_stable_id,
            target_type=value.target_type,
            membership_state="CURRENT",
        )


class Neo4jGraphRepository:
    """Managed-transaction repository used only after CP00 selects compatible constraints."""

    def __init__(self, runtime: Neo4jRuntime) -> None:
        self._runtime = runtime

    def write_page(self, page: GraphWritePageV1) -> GraphWriteResultV1:
        return self._runtime.execute_write(self._write_page, page=page)

    @staticmethod
    def _write_page(
        transaction: ManagedTransaction, *, page: GraphWritePageV1
    ) -> GraphWriteResultV1:
        existing = transaction.run(
            READ_PAGE_RECEIPT,
            organization_id=page.organization_id,
            route_id=page.route_id,
            page_key=page.page_key,
        ).single()
        if existing is not None:
            if existing["page_checksum"] != page.page_checksum:
                return GraphWriteResultV1(
                    status="CONFLICT",
                    error=SafeErrorV1(
                        code="PAGE_CHECKSUM_CONFLICT",
                        retryable=False,
                        safe_message="page identity already has a different checksum",
                    ),
                )
            return GraphWriteResultV1(
                status="UNCHANGED",
                receipt=GraphPageReceiptV1(
                    organization_id=page.organization_id,
                    route_id=page.route_id,
                    page_key=page.page_key,
                    page_checksum=page.page_checksum,
                    graph_root=existing["graph_root"],
                    accepted_count=existing["accepted_count"],
                    inserted_count=0,
                    unchanged_count=existing["accepted_count"],
                ),
            )
        transaction.run(
            UPSERT_MANIFEST,
            organization_id=page.organization_id,
            scope_key=page.scope_key,
            manifest_id=page.manifest_id,
            manifest_version=page.manifest_version,
            manifest_checksum=page.manifest_checksum,
        ).single(strict=True)
        for entity in page.entities:
            record = transaction.run(
                UPSERT_ENTITY,
                organization_id=page.organization_id,
                stable_id=entity.stable_id,
                entity_type=entity.entity_type,
                snapshot_id=entity.snapshot_id,
                snapshot_version=entity.snapshot_version,
                snapshot_checksum=entity.snapshot_checksum,
                materialized_checksum=entity.materialized_checksum,
                evidence_root=entity.evidence.evidence_root,
            ).single(strict=True)
            if record["checksum"] != entity.snapshot_checksum:
                raise ValueError("entity immutable checksum conflict")
            Neo4jGraphRepository._membership(
                transaction,
                page,
                "ENTITY_VERSION",
                entity.stable_id,
                entity.snapshot_checksum,
            )
        for relation in page.relations:
            record = transaction.run(
                UPSERT_RELATION,
                organization_id=page.organization_id,
                relation_id=relation.relation_id,
                relation_type=relation.relation_type,
                relation_version=relation.relation_version,
                relation_checksum=relation.relation_checksum,
                source_stable_id=relation.source_stable_id,
                target_stable_id=relation.target_stable_id,
                materialized_checksum=relation.materialized_checksum,
                evidence_root=relation.evidence.evidence_root,
            ).single(strict=True)
            if record["checksum"] != relation.relation_checksum:
                raise ValueError("relation immutable checksum conflict")
            Neo4jGraphRepository._membership(
                transaction,
                page,
                "RELATION_VERSION",
                relation.relation_id,
                relation.relation_checksum,
            )
        root = graph_root(page.model_dump(mode="json"))
        count = len(page.entities) + len(page.relations) + len(page.semantic_bindings)
        transaction.run(
            WRITE_PAGE_RECEIPT,
            organization_id=page.organization_id,
            route_id=page.route_id,
            page_key=page.page_key,
            page_checksum=page.page_checksum,
            graph_root=root,
            accepted_count=count,
        ).single(strict=True)
        return GraphWriteResultV1(
            status="INSERTED",
            receipt=GraphPageReceiptV1(
                organization_id=page.organization_id,
                route_id=page.route_id,
                page_key=page.page_key,
                page_checksum=page.page_checksum,
                graph_root=root,
                accepted_count=count,
                inserted_count=count,
                unchanged_count=0,
            ),
        )

    @staticmethod
    def _membership(
        transaction: ManagedTransaction,
        page: GraphWritePageV1,
        kind: str,
        object_key: str,
        checksum: str,
    ) -> None:
        record = transaction.run(
            UPSERT_MEMBERSHIP,
            organization_id=page.organization_id,
            scope_key=page.scope_key,
            manifest_id=page.manifest_id,
            manifest_version=page.manifest_version,
            manifest_checksum=page.manifest_checksum,
            object_key=object_key,
            object_kind=kind,
            object_checksum=checksum,
        ).single(strict=True)
        if record["checksum"] != checksum:
            raise ValueError("membership immutable checksum conflict")

    def read_receipt(
        self, organization_id: str, route_id: str, page_key: str
    ) -> GraphPageReceiptV1 | None:
        def read(transaction: ManagedTransaction) -> GraphPageReceiptV1 | None:
            record = transaction.run(
                READ_PAGE_RECEIPT,
                organization_id=organization_id,
                route_id=route_id,
                page_key=page_key,
            ).single()
            if record is None:
                return None
            return GraphPageReceiptV1(
                organization_id=organization_id,
                route_id=route_id,
                page_key=page_key,
                page_checksum=record["page_checksum"],
                graph_root=record["graph_root"],
                accepted_count=record["accepted_count"],
                inserted_count=record["accepted_count"],
                unchanged_count=0,
            )

        return self._runtime.execute_read(read)

    def apply_visibility(self, command: GraphVisibilityCommandV1) -> GraphVisibilityResultV1:
        return GraphVisibilityResultV1(
            status="REJECTED",
            projection_version=command.expected_projection_version,
            changed_membership_count=0,
            error=SafeErrorV1(
                code="CP02_NOT_ACCEPTED",
                retryable=False,
                safe_message="real graph visibility is disabled pending M04 acceptance",
            ),
        )

    def read(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        return GraphReadResultV1(
            status="UNAVAILABLE",
            error=SafeErrorV1(
                code="CP00_CP02_NOT_ACCEPTED",
                retryable=False,
                safe_message="real graph reads are disabled pending capability acceptance",
            ),
        )


__all__ = ["InMemoryGraphRepository", "Neo4jGraphRepository"]
