"""Neo4j and deterministic in-memory graph repositories."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any, cast

from neo4j import ManagedTransaction, unit_of_work
from neo4j.exceptions import Neo4jError

from data_platform.layer3_storage.m03_knowledge_graph.domain.integrity import (
    classify_replay,
    graph_root,
)
from data_platform.layer3_storage.m03_knowledge_graph.domain.relations import ALLOWED_ENDPOINTS
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import (
    MembershipState,
    SafeErrorV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.read import (
    GraphEdgeV1,
    GraphNodeV1,
    GraphPathV1,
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

from .driver import Neo4jRuntime
from .queries import (
    ACTIVATE_MEMBERSHIPS,
    ADVANCE_PROJECTION,
    DEFERRED_OUTCOMES,
    MANIFEST_MATERIALIZED,
    NEIGHBORS,
    PINNED_VISIBLE,
    READ_ENTITY_DETAILS,
    READ_ENTITY_MEMBERSHIPS,
    READ_PAGE_RECEIPT,
    READ_PROJECTION,
    READ_RELATION_DETAILS,
    READ_VISIBILITY_COMMAND,
    RESOLVE_DEFERRED,
    RETIRE_CURRENT_MEMBERSHIPS,
    REVOKE_MEMBERSHIPS,
    UPSERT_DEFERRED_RELATIONS,
    UPSERT_ENTITIES,
    UPSERT_MANIFEST,
    UPSERT_MEMBERSHIPS,
    UPSERT_RELATIONS,
    WRITE_PAGE_RECEIPT,
    WRITE_VISIBILITY_COMMAND,
    path_query,
)

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class _Projection:
    version: int = 0
    manifest_version: int | None = None
    checksum: str | None = None
    revoked: bool = False
    manifest_id: str | None = None


@dataclass(frozen=True, slots=True)
class GraphProjection:
    manifest_id: str | None
    manifest_version: int | None
    projection_version: int
    revoked: bool = False


def _stale(version: int, code: str, *, retryable: bool) -> GraphVisibilityResultV1:
    return GraphVisibilityResultV1(
        status="STALE",
        projection_version=version,
        changed_membership_count=0,
        error=SafeErrorV1(
            code=code, retryable=retryable, safe_message="graph visibility projection is stale"
        ),
    )


def _rejected(version: int, code: str) -> GraphVisibilityResultV1:
    return GraphVisibilityResultV1(
        status="REJECTED",
        projection_version=version,
        changed_membership_count=0,
        error=SafeErrorV1(
            code=code, retryable=False, safe_message="graph visibility command rejected"
        ),
    )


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
        count = page.item_count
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
        projection.manifest_id = command.manifest_id
        projection.revoked = command.action == "REVOKE"
        result = GraphVisibilityResultV1(
            status="APPLIED", projection_version=projection.version, changed_membership_count=1
        )
        self.commands[command_key] = (command.command_checksum, result)
        return result

    def current_projection(self, organization_id: str, scope_key: str) -> GraphProjection:
        projection = self.projections.get((organization_id, scope_key))
        if projection is None:
            return GraphProjection(None, None, 0)
        return GraphProjection(
            projection.manifest_id,
            projection.manifest_version,
            projection.version,
            projection.revoked,
        )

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
            evidence_reference_ids=value.evidence.reference_ids,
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
        org: dict[str, Any] = {"organization_id": page.organization_id}
        entities = {entity.stable_id: entity.snapshot_checksum for entity in page.entities}
        relations = {
            relation.relation_id: relation.relation_checksum for relation in page.relations
        }
        _require_rows(
            transaction.run(
                UPSERT_ENTITIES,
                rows=[
                    {
                        "stable_id": entity.stable_id,
                        "entity_type": entity.entity_type,
                        "snapshot_id": entity.snapshot_id,
                        "snapshot_version": entity.snapshot_version,
                        "snapshot_checksum": entity.snapshot_checksum,
                        "materialized_checksum": entity.materialized_checksum,
                        "evidence_root": entity.evidence.evidence_root,
                        "evidence_reference_ids": list(entity.evidence.reference_ids),
                    }
                    for entity in page.entities
                ],
                **org,
            ),
            entities,
            "entity",
        )
        _require_rows(
            transaction.run(
                UPSERT_RELATIONS,
                rows=[
                    {
                        "relation_id": relation.relation_id,
                        "relation_type": relation.relation_type,
                        "relation_version": relation.relation_version,
                        "relation_checksum": relation.relation_checksum,
                        "source_stable_id": relation.source_stable_id,
                        "target_stable_id": relation.target_stable_id,
                        "materialized_checksum": relation.materialized_checksum,
                        "evidence_root": relation.evidence.evidence_root,
                        "evidence_reference_ids": list(relation.evidence.reference_ids),
                    }
                    for relation in page.relations
                ],
                **org,
            ),
            relations,
            "relation",
        )
        if page.deferred_relations:
            _require_rows(
                transaction.run(
                    UPSERT_DEFERRED_RELATIONS,
                    rows=[
                        {
                            "relation_id": relation.relation_id,
                            "relation_type": relation.relation_type,
                            "relation_version": relation.relation_version,
                            "relation_checksum": relation.relation_checksum,
                            "source_stable_id": relation.source_stable_id,
                            "target_stable_id": relation.target_stable_id,
                            "materialized_checksum": relation.materialized_checksum,
                            "evidence_root": relation.evidence.evidence_root,
                            "evidence_reference_ids": list(relation.evidence.reference_ids),
                        }
                        for relation in page.deferred_relations
                    ],
                    scope_key=page.scope_key,
                    manifest_id=page.manifest_id,
                    manifest_version=page.manifest_version,
                    manifest_checksum=page.manifest_checksum,
                    **org,
                ),
                {item.relation_id: item.relation_checksum for item in page.deferred_relations},
                "deferred relation",
            )
        memberships = [
            {"object_key": key, "object_kind": "ENTITY_VERSION", "object_checksum": checksum}
            for key, checksum in entities.items()
        ] + [
            {"object_key": key, "object_kind": "RELATION_VERSION", "object_checksum": checksum}
            for key, checksum in relations.items()
        ]
        _require_rows(
            transaction.run(
                UPSERT_MEMBERSHIPS,
                rows=memberships,
                scope_key=page.scope_key,
                manifest_id=page.manifest_id,
                manifest_version=page.manifest_version,
                manifest_checksum=page.manifest_checksum,
                **org,
            ),
            {row["object_key"]: row["object_checksum"] for row in memberships},
            "membership",
        )
        root = graph_root(page.model_dump(mode="json"))
        count = page.item_count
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
        return self._runtime.execute_write(self._apply_visibility, command=command)

    @staticmethod
    def _apply_visibility(
        transaction: ManagedTransaction, *, command: GraphVisibilityCommandV1
    ) -> GraphVisibilityResultV1:
        keys: dict[str, Any] = {
            "organization_id": command.organization_id,
            "scope_key": command.scope_key,
        }
        prior = transaction.run(
            READ_VISIBILITY_COMMAND,
            organization_id=command.organization_id,
            command_id=command.command_id,
        ).single()
        if prior is not None:
            if prior["command_checksum"] != command.command_checksum:
                return _rejected(int(prior["projection_version"]), "COMMAND_CHECKSUM_CONFLICT")
            return GraphVisibilityResultV1(
                status="UNCHANGED",
                projection_version=int(prior["projection_version"]),
                changed_membership_count=int(prior["changed_membership_count"]),
            )
        projection = transaction.run(READ_PROJECTION, **keys).single()
        version = 0 if projection is None else int(projection["version"] or 0)
        previous = None if projection is None else projection["manifest_version"]
        if version != command.expected_projection_version or (
            previous != command.expected_previous_manifest_version
        ):
            return _stale(version, "STALE_PROJECTION", retryable=True)
        if previous is not None and command.manifest_version < int(previous):
            return _stale(version, "MANIFEST_REGRESSION", retryable=False)
        if command.action == "ACTIVATE":
            found = transaction.run(
                MANIFEST_MATERIALIZED,
                manifest_id=command.manifest_id,
                manifest_version=command.manifest_version,
                manifest_checksum=command.manifest_checksum,
                **keys,
            ).single(strict=True)
            if int(found["found"]) == 0:
                return _rejected(version, "MANIFEST_NOT_MATERIALIZED")
        advanced = transaction.run(
            ADVANCE_PROJECTION,
            expected_projection_version=command.expected_projection_version,
            manifest_id=command.manifest_id,
            manifest_version=command.manifest_version,
            manifest_checksum=command.manifest_checksum,
            receipt_id=command.completed_receipt_id,
            revoked=command.action == "REVOKE",
            **keys,
        ).single()
        if advanced is None:
            return _stale(version, "STALE_PROJECTION", retryable=True)
        changed = 0
        deferred: dict[str, int] = {}
        if command.action == "ACTIVATE":
            deferred = _resolve_deferred(transaction, command)
            for query in (RETIRE_CURRENT_MEMBERSHIPS, ACTIVATE_MEMBERSHIPS):
                record = transaction.run(query, manifest_id=command.manifest_id, **keys)
                changed += int(record.single(strict=True)["changed"])
        else:
            record = transaction.run(REVOKE_MEMBERSHIPS, manifest_id=command.manifest_id, **keys)
            changed = int(record.single(strict=True)["changed"])
        projection_version = int(advanced["version"])
        transaction.run(
            WRITE_VISIBILITY_COMMAND,
            organization_id=command.organization_id,
            command_id=command.command_id,
            command_checksum=command.command_checksum,
            projection_version=projection_version,
            changed_membership_count=changed,
            deferred_resolved=deferred.get("RESOLVED", 0),
            deferred_skipped_outside_manifest=deferred.get("SKIPPED_OUTSIDE_MANIFEST", 0),
            deferred_skipped_endpoint_type=deferred.get("SKIPPED_ENDPOINT_TYPE", 0),
        ).single(strict=True)
        if deferred:
            LOGGER.info(
                "l3_m03_deferred_relations manifest=%s@%s %s",
                command.manifest_id,
                command.manifest_version,
                ",".join(f"{state}={count}" for state, count in sorted(deferred.items())),
            )
        return GraphVisibilityResultV1(
            status="APPLIED",
            projection_version=projection_version,
            changed_membership_count=changed,
        )

    def current_projection(self, organization_id: str, scope_key: str) -> GraphProjection:
        def read(transaction: ManagedTransaction) -> GraphProjection:
            record = transaction.run(
                READ_PROJECTION, organization_id=organization_id, scope_key=scope_key
            ).single()
            if record is None:
                return GraphProjection(None, None, 0)
            return GraphProjection(
                record["manifest_id"],
                None if record["manifest_version"] is None else int(record["manifest_version"]),
                int(record["version"] or 0),
                bool(record["revoked"]),
            )

        return self._runtime.execute_read(read)

    def read(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        def work(transaction: ManagedTransaction) -> GraphReadResultV1:
            return Neo4jGraphRepository._read(transaction, request=request)

        timed = unit_of_work(timeout=request.timeout_ms / 1000)(work)
        try:
            return self._runtime.execute_read(timed)
        except _GraphIntegrityError:
            return GraphReadResultV1(
                status="UNAVAILABLE",
                error=SafeErrorV1(
                    code="GRAPH_INTEGRITY",
                    retryable=False,
                    safe_message="graph membership does not match stored versions",
                ),
            )
        except Neo4jError:
            return GraphReadResultV1(
                status="UNAVAILABLE",
                error=SafeErrorV1(
                    code="GRAPH_READ_FAILED",
                    retryable=True,
                    safe_message="graph read failed or exceeded its time budget",
                ),
            )

    @staticmethod
    def _read(transaction: ManagedTransaction, *, request: GraphReadRequestV1) -> GraphReadResultV1:
        selected = Neo4jGraphRepository._select(transaction, request)
        if isinstance(selected, GraphReadResultV1):
            return selected
        manifest_id, manifest_checksum, states = selected
        params: dict[str, Any] = {
            "organization_id": request.organization_id,
            "scope_key": request.selector.scope_key,
            "manifest_id": manifest_id,
            "states": list(states),
            "anchor_stable_id": request.anchor_stable_id,
            "entity_types": list(request.entity_types),
            "relation_types": list(request.relation_types),
            "first": _FIRST_HOP[request.direction],
        }
        if request.query == "NEIGHBORS":
            return Neo4jGraphRepository._neighbors(transaction, request, params, manifest_checksum)
        return Neo4jGraphRepository._paths(transaction, request, params)

    @staticmethod
    def _select(
        transaction: ManagedTransaction, request: GraphReadRequestV1
    ) -> tuple[str, str, tuple[str, ...]] | GraphReadResultV1:
        """Resolve the manifest a read is pinned to, failing closed on lag/revocation."""
        selector = request.selector
        keys: dict[str, Any] = {
            "organization_id": request.organization_id,
            "scope_key": selector.scope_key,
        }
        if selector.mode == "CURRENT":
            projection = transaction.run(READ_PROJECTION, **keys).single()
            if (
                projection is None
                or bool(projection["revoked"])
                or projection["manifest_id"] is None
                or projection["manifest_checksum"] != selector.current_token
            ):
                return _not_ready("VISIBILITY_LAG", "graph current projection is not ready")
            return str(projection["manifest_id"]), str(projection["manifest_checksum"]), _CURRENT
        if not (selector.manifest_id and selector.manifest_version and selector.manifest_checksum):
            raise ValueError("PINNED requires exact manifest identity")  # contract guarantees it
        found = transaction.run(
            MANIFEST_MATERIALIZED,
            manifest_id=selector.manifest_id,
            manifest_version=selector.manifest_version,
            manifest_checksum=selector.manifest_checksum,
            **keys,
        ).single(strict=True)
        visible = transaction.run(
            PINNED_VISIBLE, manifest_id=selector.manifest_id, states=list(_PINNED), **keys
        ).single()
        if int(found["found"]) == 0 or visible is None:
            return _not_ready(
                "PINNED_NOT_VISIBLE", "pinned manifest is not visible in the graph", retryable=False
            )
        return selector.manifest_id, selector.manifest_checksum, _PINNED

    @staticmethod
    def _neighbors(
        transaction: ManagedTransaction,
        request: GraphReadRequestV1,
        params: dict[str, Any],
        manifest_checksum: str,
    ) -> GraphReadResultV1:
        binding = _cursor_binding(request, manifest_checksum)
        after = ""
        if request.cursor is not None:
            decoded = _decode_cursor(request.cursor, binding)
            if decoded is None:
                return _not_ready("CURSOR_MISMATCH", "cursor does not match this read", False)
            after = decoded
        rows = list(transaction.run(NEIGHBORS, after=after, limit=request.limit + 1, **params))
        more = len(rows) > request.limit
        rows = rows[: request.limit]
        anchor = transaction.run(
            READ_ENTITY_MEMBERSHIPS, stable_ids=[request.anchor_stable_id], **params
        ).single()
        if anchor is None:
            return GraphReadResultV1(status="READY")  # the anchor is not in this manifest
        members = {request.anchor_stable_id: (anchor["checksum"], anchor["state"])}
        members.update({row["stable_id"]: (row["checksum"], row["state"]) for row in rows})
        relations = [
            (row["relation_id"], row["relation_checksum"], row["relation_state"]) for row in rows
        ]
        nodes = _load_nodes(transaction, request.organization_id, members)
        edges = _load_edges(transaction, request.organization_id, relations)
        cursor = _encode_cursor(binding, rows[-1]["relation_id"]) if more and rows else None
        return GraphReadResultV1(
            status="READY",
            nodes=tuple(nodes[key] for key in sorted(nodes)),
            edges=tuple(edges[relation_id] for relation_id, _, _ in relations),
            next_cursor=cursor,
        )

    @staticmethod
    def _paths(
        transaction: ManagedTransaction, request: GraphReadRequestV1, params: dict[str, Any]
    ) -> GraphReadResultV1:
        found: list[Any] = []
        for depth in range(1, request.max_depth + 1):  # shortest paths first, like a BFS
            remaining = request.limit - len(found)
            if remaining <= 0:
                break
            found.extend(
                transaction.run(
                    path_query(depth),
                    target_stable_id=request.target_stable_id,
                    limit=remaining,
                    **params,
                )
            )
        members: dict[str, tuple[str, str]] = {}
        relations: dict[str, tuple[str, str, str]] = {}
        for row in found:
            for stable_id, checksum, state in zip(
                row["node_ids"], row["node_checksums"], row["node_states"], strict=True
            ):
                members[stable_id] = (checksum, state)
            for relation_id, checksum, state in zip(
                row["relation_ids"], row["relation_checksums"], row["relation_states"], strict=True
            ):
                relations[relation_id] = (relation_id, checksum, state)
        nodes = _load_nodes(transaction, request.organization_id, members)
        edges = _load_edges(transaction, request.organization_id, list(relations.values()))
        paths = tuple(
            GraphPathV1(
                nodes=tuple(nodes[value] for value in row["node_ids"]),
                edges=tuple(edges[value] for value in row["relation_ids"]),
            )
            for row in found
        )
        return GraphReadResultV1(status="READY", paths=paths)


class _GraphIntegrityError(Exception):
    """A membership points at a version that is not stored; never retried as transient."""


def _resolve_deferred(
    transaction: ManagedTransaction, command: GraphVisibilityCommandV1
) -> dict[str, int]:
    """Turn the manifest's deferred cross-batch relations into relations, or record a skip."""
    keys: dict[str, Any] = {
        "organization_id": command.organization_id,
        "scope_key": command.scope_key,
        "manifest_id": command.manifest_id,
        "manifest_version": command.manifest_version,
        "manifest_checksum": command.manifest_checksum,
    }
    allowed = [
        {"relation_type": kind.value, "source_type": ends[0].value, "target_type": ends[1].value}
        for kind, ends in ALLOWED_ENDPOINTS.items()
    ]
    transaction.run(RESOLVE_DEFERRED, allowed=allowed, **keys).consume()
    return {
        str(record["state"]): int(record["count"])
        for record in transaction.run(DEFERRED_OUTCOMES, **keys)
    }


def _require_rows(result: Any, expected: dict[str, str], kind: str) -> None:
    """Every written object must come back with exactly its immutable checksum."""
    stored = {str(row["key"]): row["checksum"] for row in result}
    if stored.keys() != expected.keys():
        raise ValueError(f"{kind} write incomplete (type conflict or missing endpoint)")
    if any(stored[key] != checksum for key, checksum in expected.items()):
        raise ValueError(f"{kind} immutable checksum conflict")


_CURRENT = ("CURRENT",)
_PINNED = ("CURRENT", "HISTORICAL")
_FIRST_HOP = {"OUTGOING": "SOURCE", "INCOMING": "TARGET", "BOTH": "ANY"}


def _not_ready(code: str, message: str, retryable: bool = True) -> GraphReadResultV1:
    return GraphReadResultV1(
        status="NOT_READY",
        error=SafeErrorV1(code=code, retryable=retryable, safe_message=message),
    )


def _cursor_binding(request: GraphReadRequestV1, manifest_checksum: str) -> str:
    """A cursor only continues the exact same read over the exact same manifest."""
    payload = json.dumps(
        {
            "organization_id": request.organization_id,
            "scope_key": request.selector.scope_key,
            "manifest_checksum": manifest_checksum,
            "anchor": request.anchor_stable_id,
            "direction": request.direction,
            "entity_types": sorted(request.entity_types),
            "relation_types": sorted(request.relation_types),
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _encode_cursor(binding: str, after: str) -> str:
    raw = json.dumps({"b": binding, "a": after}, separators=(",", ":"), sort_keys=True)
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str, binding: str) -> str | None:
    try:
        value = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(value, dict) or value.get("b") != binding:
        return None
    after = value.get("a")
    return after if isinstance(after, str) and after else None


def _load_nodes(
    transaction: ManagedTransaction, organization_id: str, members: dict[str, tuple[str, str]]
) -> dict[str, GraphNodeV1]:
    if not members:
        return {}
    items = [{"stable_id": key, "checksum": value[0]} for key, value in sorted(members.items())]
    nodes: dict[str, GraphNodeV1] = {}
    for row in transaction.run(READ_ENTITY_DETAILS, organization_id=organization_id, items=items):
        stable_id = row["stable_id"]
        if stable_id in nodes:
            continue
        nodes[stable_id] = GraphNodeV1(
            stable_id=stable_id,
            entity_type=row["entity_type"],
            snapshot_checksum=row["snapshot_checksum"],
            artifact_id=row["snapshot_id"],
            artifact_checksum=row["materialized_checksum"],
            membership_state=cast(MembershipState, members[stable_id][1]),
            evidence_reference_ids=tuple(row["evidence_reference_ids"]),
        )
    if nodes.keys() != members.keys():
        raise _GraphIntegrityError("membership references a missing entity version")
    return nodes


def _load_edges(
    transaction: ManagedTransaction,
    organization_id: str,
    relations: list[tuple[str, str, str]],
) -> dict[str, GraphEdgeV1]:
    if not relations:
        return {}
    states = {relation_id: state for relation_id, _, state in relations}
    items = [{"relation_id": key, "checksum": checksum} for key, checksum, _ in relations]
    edges: dict[str, GraphEdgeV1] = {}
    for row in transaction.run(READ_RELATION_DETAILS, organization_id=organization_id, items=items):
        relation_id = row["relation_id"]
        edges[relation_id] = GraphEdgeV1(
            relation_id=relation_id,
            relation_type=row["relation_type"],
            relation_version=int(row["relation_version"]),
            relation_checksum=row["relation_checksum"],
            source_stable_id=row["source_stable_id"],
            source_type=row["source_type"],
            target_stable_id=row["target_stable_id"],
            target_type=row["target_type"],
            membership_state=cast(MembershipState, states[relation_id]),
            evidence_reference_ids=tuple(row.get("evidence_reference_ids") or ()),
        )
    if edges.keys() != states.keys():
        raise _GraphIntegrityError("membership references a missing relation version")
    return edges


__all__ = ["GraphProjection", "InMemoryGraphRepository", "Neo4jGraphRepository"]
