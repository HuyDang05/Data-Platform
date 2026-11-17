"""Deterministic immutable workflow snapshots."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from data_platform.layer1.contracts.v1 import ConnectorReadReferenceV1, PublishedAssetV1

from .policy import WorkflowPolicy
from .routing import resolve_asset_route


@dataclass(frozen=True, slots=True)
class SnapshotNode:
    node_key: str
    asset_id: str
    target_module: str
    operation: str
    activation_mode: str
    input_profile: str | None = None
    chunk_policy_root: str | None = None
    embedding_profile_root: str | None = None


@dataclass(frozen=True, slots=True)
class SnapshotEdge:
    predecessor: str
    successor: str


@dataclass(frozen=True, slots=True)
class WorkflowSnapshot:
    snapshot_id: UUID
    policy_id: str
    policy_version: str
    policy_checksum: str
    deadline_at: datetime
    max_attempts_per_step: int
    max_total_attempts: int
    read_reference: ConnectorReadReferenceV1
    assets: tuple[PublishedAssetV1, ...]
    nodes: tuple[SnapshotNode, ...]
    edges: tuple[SnapshotEdge, ...]
    checksum: str
    completion_mode: str = "INTERMEDIATE_ONLY"
    generation: int = 0


def build_snapshot(
    *,
    snapshot_id: UUID,
    assets: tuple[PublishedAssetV1, ...],
    read_reference: ConnectorReadReferenceV1,
    policy: WorkflowPolicy,
    started_at: datetime,
) -> WorkflowSnapshot:
    nodes: list[SnapshotNode] = []
    edges: list[SnapshotEdge] = []
    for asset in sorted(assets, key=lambda item: item.asset_id):
        route = resolve_asset_route(asset.data_kind)
        if route.support_status != "IMPLEMENTED":
            raise ValueError(route.reason_code)
        reader_module, reader_op = route.target_module, route.operation
        reader = f"{asset.asset_id}:read"
        normalize = f"{asset.asset_id}:normalize"
        nodes.extend(
            (
                SnapshotNode(reader, asset.asset_id, reader_module, reader_op, "ALWAYS"),
                SnapshotNode(normalize, asset.asset_id, "L2-M04", "NORMALIZE_DATA", "ALWAYS"),
            )
        )
        edges.append(SnapshotEdge(reader, normalize))
        entity_key = f"{asset.asset_id}:entities"
        for enabled, suffix, module, operation in (
            (policy.enable_m05, "entities", "L2-M05", "RESOLVE_ENTITIES"),
            (policy.enable_m06, "semantics", "L2-M06", "EXTRACT_SEMANTICS"),
            (policy.enable_m07, "embedding", "L2-M07", "CHUNK_AND_EMBED"),
        ):
            key = f"{asset.asset_id}:{suffix}"
            nodes.append(
                SnapshotNode(
                    key,
                    asset.asset_id,
                    module,
                    operation,
                    (
                        "MANUAL"
                        if enabled and module == "L2-M05"
                        else "CONDITIONAL"
                        if enabled
                        else "DISABLED"
                    ),
                    policy.m07_input_profile if module == "L2-M07" else None,
                )
            )
            predecessor = normalize
            if (
                module == "L2-M06"
                and enabled
                and policy.semantic_dependency_profile == "M04_AND_M05"
            ):
                predecessor = entity_key
            if module == "L2-M07" and enabled:
                predecessor = select_m07_predecessor(
                    asset_id=asset.asset_id,
                    input_profile=policy.m07_input_profile,
                    semantic_enabled=policy.enable_m06,
                )
            edges.append(SnapshotEdge(predecessor, key))
    if policy.enable_m08:
        gate = "run:quality"
        nodes.append(SnapshotNode(gate, "", "L2-M08", "VALIDATE_QUALITY", "GATE"))
        predecessors = [
            node.node_key
            for node in nodes
            if node.activation_mode != "DISABLED"
            and node.target_module in {"L2-M05", "L2-M06", "L2-M07"}
        ]
        if not predecessors:
            predecessors = [node.node_key for node in nodes if node.target_module == "L2-M04"]
        for predecessor in predecessors:
            edges.append(SnapshotEdge(predecessor, gate))
    material = {
        "policy_id": policy.policy_id,
        "policy_version": policy.version,
        "policy_checksum": policy.checksum,
        "deadline_at": (started_at + policy.deadline).isoformat(),
        "max_attempts_per_step": policy.max_attempts_per_step,
        "max_total_attempts": policy.max_total_attempts,
        "semantic_dependency_profile": policy.semantic_dependency_profile,
        "m07_input_profile": policy.m07_input_profile,
        "completion_mode": policy.completion_mode,
        "generation": 0,
        "reference_id": str(read_reference.reference_id),
        "reference_expires_at": read_reference.expires_at.isoformat(),
        "assets": [
            {
                "asset_id": asset.asset_id,
                "data_kind": asset.data_kind,
                "mime_type": asset.mime_type,
                "provider_version": asset.provider_version,
                "checksum": asset.checksum,
                "etag": asset.etag,
            }
            for asset in sorted(assets, key=lambda item: item.asset_id)
        ],
        "nodes": [asdict(node) for node in nodes],
        "edges": [asdict(edge) for edge in edges],
    }
    checksum = sha256(
        json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return WorkflowSnapshot(
        snapshot_id,
        policy.policy_id,
        policy.version,
        policy.checksum,
        started_at + policy.deadline,
        policy.max_attempts_per_step,
        policy.max_total_attempts,
        read_reference,
        tuple(sorted(assets, key=lambda item: item.asset_id)),
        tuple(nodes),
        tuple(edges),
        checksum,
        policy.completion_mode,
        0,
    )


def select_m07_predecessor(*, asset_id: str, input_profile: str, semantic_enabled: bool) -> str:
    """Resolve the exact M07 dependency without silently falling back."""
    if input_profile in {"DOCUMENT_TEXT", "RECORD_TEXT"}:
        return f"{asset_id}:normalize"
    if input_profile == "SEMANTIC_TEXT" and semantic_enabled:
        return f"{asset_id}:semantics"
    if input_profile == "SEMANTIC_TEXT":
        raise ValueError("SEMANTIC_TEXT requires an enabled accepted M06 dependency")
    raise ValueError("unsupported M07 input profile")


__all__ = [
    "SnapshotEdge",
    "SnapshotNode",
    "WorkflowSnapshot",
    "build_snapshot",
    "select_m07_predecessor",
]
