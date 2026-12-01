"""Translation through only the public L3-M03 graph-read V1 contract."""

from __future__ import annotations

from data_platform.layer3_storage.m03_knowledge_graph.public.v1 import (
    AuthorizationContextV1,
    GraphEdgeV1,
    GraphNodeV1,
    GraphReadPortV1,
    GraphReadRequestV1,
    GraphReadResultV1,
    GraphSnapshotSelectorV1,
)

from ..application.ports import GraphReadOutcome, GraphReadRequest
from ..domain.topology import GraphNode, GraphPath, StoredEdge
from ..domain.values import EntityType, MembershipState, RelationType, SelectorMode, checksum


class L3GraphReadAdapter:
    def __init__(self, port: GraphReadPortV1, *, accepted_producer_contract: bool = False) -> None:
        self._port = port
        self._accepted = accepted_producer_contract

    def read(self, request: GraphReadRequest) -> GraphReadOutcome:
        if not self._accepted:
            raise RuntimeError("L3-M03 graph-read contract is not accepted for M05 execution")
        return from_l3_response(self._port.read(to_l3_request(request)))


def to_l3_request(request: GraphReadRequest) -> GraphReadRequestV1:
    binding = request.binding
    if binding.mode is SelectorMode.CURRENT:
        # L3-M03 owns the CURRENT token: the manifest checksum of its active projection (the
        # M04 head token is an opaque catalog value the graph store never sees).
        token = binding.manifest_checksum
        checksum(token, "CURRENT manifest_checksum")
        selector = GraphSnapshotSelectorV1(
            mode="CURRENT", scope_key=binding.scope_key, current_token=token
        )
    else:
        selector = GraphSnapshotSelectorV1(
            mode="PINNED",
            scope_key=binding.scope_key,
            manifest_id=binding.manifest_id,
            manifest_version=binding.manifest_version,
            manifest_checksum=binding.manifest_checksum,
        )
    auth = request.authorization
    directive = request.directive
    return GraphReadRequestV1(
        query=directive.query_family.value,
        organization_id=request.organization_id,
        authorization=AuthorizationContextV1(
            principal_id=auth.principal_id,
            roles=auth.roles,
            data_scopes=auth.permitted_scope_keys,
            purpose_code=auth.purpose_code,
            policy_version=auth.policy.version,
        ),
        selector=selector,
        anchor_stable_id=directive.anchor.stable_id,
        target_stable_id=directive.target.stable_id if directive.target is not None else None,
        entity_types=tuple(item.value for item in directive.entity_types),
        relation_types=tuple(item.value for item in directive.relation_types),
        direction=directive.direction.value,
        max_depth=request.max_depth,
        limit=request.limit,
        cursor=request.cursor,
        timeout_ms=request.timeout_ms,
    )


def from_l3_response(response: GraphReadResultV1) -> GraphReadOutcome:
    nodes = tuple(_node(item) for item in response.nodes)
    edges = tuple(_edge(item) for item in response.edges)
    paths = tuple(
        GraphPath(
            tuple(_node(item) for item in path.nodes),
            tuple(_edge(item) for item in path.edges),
        )
        for path in response.paths
    )
    return GraphReadOutcome(
        response.status,
        nodes,
        edges,
        paths,
        response.next_cursor,
        response.error.code if response.error is not None else None,
        response.error.retryable if response.error is not None else False,
    )


def _membership(value: str) -> MembershipState:
    if value not in {"CURRENT", "HISTORICAL"}:
        raise ValueError("non-serving graph membership cannot be admitted")
    return MembershipState(value)


def _node(value: GraphNodeV1) -> GraphNode:
    return GraphNode(
        stable_id=value.stable_id,
        entity_type=EntityType(value.entity_type),
        snapshot_checksum=value.snapshot_checksum,
        artifact_id=value.artifact_id,
        artifact_checksum=value.artifact_checksum,
        membership_state=_membership(value.membership_state),
        evidence_reference_ids=value.evidence_reference_ids,
    )


def _edge(value: GraphEdgeV1) -> StoredEdge:
    return StoredEdge(
        relation_id=value.relation_id,
        relation_type=RelationType(value.relation_type),
        relation_version=value.relation_version,
        relation_checksum=value.relation_checksum,
        source_stable_id=value.source_stable_id,
        source_type=EntityType(value.source_type),
        target_stable_id=value.target_stable_id,
        target_type=EntityType(value.target_type),
        membership_state=_membership(value.membership_state),
        evidence_reference_ids=value.evidence_reference_ids,
    )


__all__ = ["L3GraphReadAdapter", "from_l3_response", "to_l3_request"]
