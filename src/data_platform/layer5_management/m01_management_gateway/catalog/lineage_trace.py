"""Bounded multi-hop lineage trace for L5-M04 over the L3-M04 one-hop lineage page.

L3-M04 ``ReadLineage`` returns the edges touching ONE node (``DOWNSTREAM`` = edges whose
``from_id`` is the node, ``UPSTREAM`` = edges whose ``to_id`` is the node) and the catalogued
endpoint facts of that page. Edges point from the derived object to what it came from
(``l2-artifact → m08-manifest`` GOVERNED_BY_MANIFEST, ``l2-artifact → source`` SOURCED_FROM,
``l3 object → l2-artifact`` MATERIALIZED_FROM, ``l2-artifact → evidence`` SUPPORTED_BY).

The Control Plane needs a small graph, so this module expands breadth-first from the anchor,
one L3-M04 call per frontier node, within a fixed call and node budget. It only composes the
public contract: no store is read directly, and nothing is cached across requests.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    LineageReadRequestV1,
    LineageReadResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.lineage import LineageSelectorV1
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    LineageTraceRequest,
)

#: Hard ceiling of L3-M04 calls per trace (each is one short read transaction).
MAX_CALLS = 24

_PREFIX_KINDS = (
    ("m08-manifest:", "MANIFEST"),
    ("l2-artifact:", "ARTIFACT"),
    ("source:", "SOURCE_REFERENCE"),
    ("evidence:", "EVIDENCE"),
    ("l3:", "STORE_OBJECT"),
)
#: Placeholders that are not catalogued and have nothing behind them to expand.
_TERMINAL_IDS = frozenset({"source:NOT_PROVIDED"})


def node_kind(node_id: str) -> str:
    return next((kind for prefix, kind in _PREFIX_KINDS if node_id.startswith(prefix)), "UNKNOWN")


def _uncatalogued(node_id: str) -> dict[str, Any]:
    """An edge endpoint L3-M04 does not catalogue (store objects, placeholders)."""
    safe: dict[str, Any] = {}
    if node_id.startswith("l3:"):
        parts = node_id.split(":", 3)
        if len(parts) == 4:
            safe = {"store_module": parts[1], "group_kind": parts[2]}
    return {
        "public_id": node_id,
        "kind": node_kind(node_id),
        "version": None,
        "checksum": None,
        "state": "MISSING" if node_id in _TERMINAL_IDS else None,
        "safe_metadata": safe,
        "catalogued": False,
    }


def trace_lineage(
    read: Callable[[LineageReadRequestV1], LineageReadResultV1],
    *,
    organization_id: str,
    principal_id: str,
    correlation_id: str,
    purpose_code: str,
    request: LineageTraceRequest,
) -> dict[str, Any]:
    nodes: dict[str, dict[str, Any]] = {}
    edges: dict[str, dict[str, Any]] = {}
    missing: set[str] = set()
    statuses: list[str] = []
    completeness: set[str] = set()
    expanded: set[str] = set()
    truncated_nodes: list[str] = []
    anchor_cursor: str | None = None
    calls = 0
    frontier = [request.anchor_id]
    hops = 0
    budget_hit = False
    for hop in range(request.depth):
        next_frontier: list[str] = []
        for node_id in frontier:
            if node_id in expanded or node_id in _TERMINAL_IDS:
                continue
            if calls >= MAX_CALLS or len(nodes) >= request.max_nodes:
                budget_hit = True
                break
            expanded.add(node_id)
            calls += 1
            result = read(
                LineageReadRequestV1(
                    organization_id=organization_id,
                    correlation_id=correlation_id,
                    principal_id=principal_id,
                    purpose_code=purpose_code,
                    # L3-M04 lineage is organization-wide; the selector is carried for audit.
                    selector=LineageSelectorV1(
                        mode="CURRENT", scope_key=request.scope_key or "ORGANIZATION"
                    ),
                    anchor_kind=request.anchor_kind if hop == 0 else "CATALOG_OBJECT",
                    anchor_id=node_id,
                    direction=request.direction,
                    limit=request.limit,
                    max_edges=12,
                    cursor=request.cursor if node_id == request.anchor_id else None,
                )
            )
            statuses.append(result.status)
            completeness.add(result.completeness)
            missing.update(result.missing_links)
            if result.next_cursor is not None:
                truncated_nodes.append(node_id)
                if node_id == request.anchor_id:
                    anchor_cursor = result.next_cursor
            for node in result.nodes:
                nodes[node.public_id] = node.model_dump(mode="json") | {"catalogued": True}
            for edge in result.edges:
                edges.setdefault(edge.edge_id, edge.model_dump(mode="json"))
                for endpoint in (edge.from_id, edge.to_id):
                    if endpoint == node_id:
                        continue
                    if len(nodes) < request.max_nodes or endpoint in nodes:
                        nodes.setdefault(endpoint, _uncatalogued(endpoint))
                        next_frontier.append(endpoint)
                    else:
                        budget_hit = True
        hops = hop + 1
        frontier = [item for item in dict.fromkeys(next_frontier) if item not in expanded]
        if not frontier or budget_hit:
            break
    nodes.setdefault(request.anchor_id, _uncatalogued(request.anchor_id))
    kept = set(nodes)
    edge_list = [
        edge for edge in edges.values() if edge["from_id"] in kept and edge["to_id"] in kept
    ]
    status = _status(statuses)
    if status == "OK" and not edge_list:
        status = "NOT_FOUND"  # L3-M04 answers OK with no edges for an unknown anchor
    overall: Literal["COMPLETE", "PARTIAL", "MISSING"] = (
        "MISSING"
        if "MISSING" in completeness
        else "PARTIAL"
        if "PARTIAL" in completeness or budget_hit or truncated_nodes
        else "COMPLETE"
    )
    return {
        "status": status,
        "completeness": overall,
        "anchor_id": request.anchor_id,
        "direction": request.direction,
        "nodes": sorted(nodes.values(), key=lambda item: (item["kind"], item["public_id"])),
        "edges": sorted(edge_list, key=lambda item: item["edge_id"]),
        "missing_links": sorted(missing),
        "next_cursor": anchor_cursor,
        "truncated_node_ids": truncated_nodes,
        "budget": {
            "hops": hops,
            "calls": calls,
            "max_calls": MAX_CALLS,
            "max_nodes": request.max_nodes,
            "exhausted": budget_hit,
        },
        "edge_semantics": "from_id is derived from / governed by to_id",
    }


def _status(statuses: list[str]) -> str:
    if not statuses:
        return "NOT_FOUND"
    for preferred in ("DENIED", "FAILED", "NOT_READY"):
        if preferred in statuses:
            return preferred
    if all(item == "NOT_FOUND" for item in statuses):
        return "NOT_FOUND"
    return "OK"


__all__ = ["MAX_CALLS", "node_kind", "trace_lineage"]
