"""Deterministic immutable workflow snapshots."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from data_platform.layer1.contracts.v1 import ConnectorReadReferenceV1, PublishedAssetV1

from .policy import WorkflowPolicy
from .routing import resolve_asset_route

#: Assets read by the document extraction module are documents (PDF, DOCX, text).
DOCUMENT_READER_MODULE = "L2-M03"
#: The single run-level L2-M08 quality node.
QUALITY_NODE_KEY = "run:quality"
#: Artifact kind of the bounded M08 input: one exact digest over every
#: predecessor output (a run has far more outputs than a command may carry).
RUN_OUTPUT_SET_KIND = "RUN_OUTPUT_SET"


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
        is_document = reader_module == DOCUMENT_READER_MODULE
        for enabled, suffix, module, operation in (
            (policy.enable_m05, "entities", "L2-M05", "RESOLVE_ENTITIES"),
            (policy.enable_m06, "semantics", "L2-M06", "EXTRACT_SEMANTICS"),
            (
                policy.enable_m07 and (policy.m07_asset_scope == "ALL" or is_document),
                "embedding",
                "L2-M07",
                "CHUNK_AND_EMBED",
            ),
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
                        if enabled
                        and (
                            module == "L2-M05"
                            or (module == "L2-M06" and policy.m06_activation == "MANUAL")
                            or (module == "L2-M07" and policy.m07_activation == "MANUAL")
                        )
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
            if module == "L2-M06" and enabled and predecessor == entity_key:
                # M06 reads the asset's M04 outputs *and* its M05 graph view;
                # both sealed batches must be exact command inputs.
                edges.append(SnapshotEdge(normalize, key))
            if module == "L2-M07" and enabled and predecessor != normalize:
                # SEMANTIC_TEXT reads the M04 text *and* the accepted M06 batch.
                edges.append(SnapshotEdge(normalize, key))
    # A documents-only thesis policy judges documents: a cohort without any
    # document gets no quality gate and completes as an intermediate run.
    has_documents = any(
        node.node_key.endswith(":read") and node.target_module == DOCUMENT_READER_MODULE
        for node in nodes
    )
    quality_gate = policy.enable_m08 and (
        policy.m07_asset_scope != "DOCUMENTS_ONLY" or has_documents
    )
    completion_mode = policy.completion_mode if quality_gate else "INTERMEDIATE_ONLY"
    if quality_gate:
        gate = QUALITY_NODE_KEY
        nodes.append(
            SnapshotNode(
                gate,
                "",
                "L2-M08",
                "VALIDATE_QUALITY",
                "MANUAL" if policy.m08_activation == "MANUAL" else "GATE",
            )
        )
        for predecessor in quality_predecessors(nodes):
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
        "completion_mode": completion_mode,
        **(
            {"m06_activation": policy.m06_activation}
            if policy.m06_activation != "CONDITIONAL"
            else {}
        ),
        **(
            {"m07_activation": policy.m07_activation}
            if policy.m07_activation != "CONDITIONAL"
            else {}
        ),
        **({"m07_asset_scope": policy.m07_asset_scope} if policy.m07_asset_scope != "ALL" else {}),
        **(
            {"m08_activation": policy.m08_activation}
            if policy.enable_m08 and policy.m08_activation != "CONDITIONAL"
            else {}
        ),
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
        completion_mode,
        0,
    )


def snapshot_checksum(snapshot: WorkflowSnapshot, *, extra: dict[str, object] | None = None) -> str:
    """Checksum of an already built snapshot (used when deriving a successor)."""
    material = {
        "policy_id": snapshot.policy_id,
        "policy_version": snapshot.policy_version,
        "policy_checksum": snapshot.policy_checksum,
        "deadline_at": snapshot.deadline_at.isoformat(),
        "max_attempts_per_step": snapshot.max_attempts_per_step,
        "max_total_attempts": snapshot.max_total_attempts,
        "completion_mode": snapshot.completion_mode,
        "generation": snapshot.generation,
        "reference_id": str(snapshot.read_reference.reference_id),
        "assets": [asset.asset_id for asset in snapshot.assets],
        "nodes": [asdict(node) for node in snapshot.nodes],
        "edges": [asdict(edge) for edge in snapshot.edges],
        **(extra or {}),
    }
    return sha256(
        json.dumps(material, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def extend_snapshot_with_semantics(
    snapshot: WorkflowSnapshot,
    *,
    snapshot_id: UUID,
    policy: WorkflowPolicy,
    deadline_at: datetime,
) -> WorkflowSnapshot:
    """Successor snapshot that adds the manual M06 gate to a completed M05 cohort.

    Every reader/normalize/entities node, and therefore every committed step
    effect, is unchanged; only the per-asset ``:semantics`` nodes become MANUAL
    and depend on both the M04 batch and the M05 batch of their asset.
    """
    if not policy.enable_m06 or policy.semantic_dependency_profile != "M04_AND_M05":
        raise ValueError("semantic extension requires an M04_AND_M05 M06 policy")
    nodes = tuple(
        replace(node, activation_mode="MANUAL")
        if node.target_module == "L2-M06" and node.node_key.endswith(":semantics")
        else node
        for node in snapshot.nodes
    )
    edges = list(snapshot.edges)
    existing = {(edge.predecessor, edge.successor) for edge in edges}
    for node in nodes:
        if node.target_module != "L2-M06":
            continue
        for predecessor in (f"{node.asset_id}:normalize", f"{node.asset_id}:entities"):
            if (predecessor, node.node_key) not in existing:
                edges.append(SnapshotEdge(predecessor, node.node_key))
                existing.add((predecessor, node.node_key))
    successor = replace(
        snapshot,
        snapshot_id=snapshot_id,
        policy_id=policy.policy_id,
        policy_version=policy.version,
        policy_checksum=policy.checksum,
        deadline_at=deadline_at,
        nodes=nodes,
        edges=tuple(edges),
        checksum="0" * 64,
    )
    return replace(
        successor,
        checksum=snapshot_checksum(
            successor, extra={"extends_snapshot": str(snapshot.snapshot_id)}
        ),
    )


def document_asset_ids(snapshot: WorkflowSnapshot) -> frozenset[str]:
    """Assets whose reader is the document extraction module."""
    return frozenset(
        node.asset_id
        for node in snapshot.nodes
        if node.node_key.endswith(":read") and node.target_module == DOCUMENT_READER_MODULE
    )


def extend_snapshot_with_embedding(
    snapshot: WorkflowSnapshot,
    *,
    snapshot_id: UUID,
    policy: WorkflowPolicy,
    deadline_at: datetime,
) -> WorkflowSnapshot:
    """Successor snapshot that adds the manual M07 gate to a cohort with M06 done.

    Every earlier node (and therefore every committed M02-M06 step effect) is
    unchanged.  ``:embedding`` nodes of documents become MANUAL and depend on
    both the asset's M04 batch and its accepted M06 batch; other assets stay
    DISABLED when the policy scope is DOCUMENTS_ONLY.
    """
    if not policy.enable_m07 or not policy.enable_m06:
        raise ValueError("embedding extension requires an M06 + M07 policy")
    documents = document_asset_ids(snapshot)
    in_scope = (
        documents
        if policy.m07_asset_scope == "DOCUMENTS_ONLY"
        else frozenset(node.asset_id for node in snapshot.nodes if node.asset_id)
    )
    semantic_nodes = {node.asset_id for node in snapshot.nodes if node.target_module == "L2-M06"}
    nodes: list[SnapshotNode] = []
    for node in snapshot.nodes:
        if node.target_module == "L2-M07" and node.node_key.endswith(":embedding"):
            enabled = node.asset_id in in_scope and node.asset_id in semantic_nodes
            nodes.append(
                replace(
                    node,
                    activation_mode="MANUAL" if enabled else "DISABLED",
                    input_profile=policy.m07_input_profile if enabled else node.input_profile,
                )
            )
        else:
            nodes.append(node)
    edges = list(snapshot.edges)
    existing = {(edge.predecessor, edge.successor) for edge in edges}
    for node in nodes:
        if node.target_module != "L2-M07" or node.activation_mode == "DISABLED":
            continue
        predecessors = [f"{node.asset_id}:normalize"]
        if policy.m07_input_profile == "SEMANTIC_TEXT":
            predecessors.append(f"{node.asset_id}:semantics")
        for predecessor in predecessors:
            if (predecessor, node.node_key) not in existing:
                edges.append(SnapshotEdge(predecessor, node.node_key))
                existing.add((predecessor, node.node_key))
    successor = replace(
        snapshot,
        snapshot_id=snapshot_id,
        policy_id=policy.policy_id,
        policy_version=policy.version,
        policy_checksum=policy.checksum,
        deadline_at=deadline_at,
        nodes=tuple(nodes),
        edges=tuple(edges),
        checksum="0" * 64,
    )
    return replace(
        successor,
        checksum=snapshot_checksum(
            successor, extra={"extends_snapshot": str(snapshot.snapshot_id), "adds": "L2-M07"}
        ),
    )


def quality_predecessors(nodes: list[SnapshotNode] | tuple[SnapshotNode, ...]) -> list[str]:
    """Every active M05-M07 node gates M08 (M04 when no later module is active)."""
    predecessors = [
        node.node_key
        for node in nodes
        if node.activation_mode != "DISABLED"
        and node.target_module in {"L2-M05", "L2-M06", "L2-M07"}
    ]
    if not predecessors:
        predecessors = [node.node_key for node in nodes if node.target_module == "L2-M04"]
    return predecessors


def extend_snapshot_with_quality(
    snapshot: WorkflowSnapshot,
    *,
    snapshot_id: UUID,
    policy: WorkflowPolicy,
    deadline_at: datetime,
) -> WorkflowSnapshot:
    """Successor snapshot that adds the manual run-level M08 gate to a finished cohort.

    Every earlier node (and therefore every committed M02-M07 step effect) is
    unchanged.  The single ``run:quality`` node depends on every active M05-M07
    node and the successor completes only by FINAL_PUBLISH (an M08 manifest).
    """
    if not policy.enable_m08 or policy.m08_activation != "MANUAL":
        raise ValueError("quality extension requires a manual-M08 policy")
    nodes = [node for node in snapshot.nodes if node.node_key != QUALITY_NODE_KEY]
    edges = [edge for edge in snapshot.edges if edge.successor != QUALITY_NODE_KEY]
    nodes.append(SnapshotNode(QUALITY_NODE_KEY, "", "L2-M08", "VALIDATE_QUALITY", "MANUAL"))
    for predecessor in quality_predecessors(nodes[:-1]):
        edges.append(SnapshotEdge(predecessor, QUALITY_NODE_KEY))
    successor = replace(
        snapshot,
        snapshot_id=snapshot_id,
        policy_id=policy.policy_id,
        policy_version=policy.version,
        policy_checksum=policy.checksum,
        deadline_at=deadline_at,
        nodes=tuple(nodes),
        edges=tuple(edges),
        completion_mode="FINAL_PUBLISH",
        checksum="0" * 64,
    )
    return replace(
        successor,
        checksum=snapshot_checksum(
            successor, extra={"extends_snapshot": str(snapshot.snapshot_id), "adds": "L2-M08"}
        ),
    )


def run_output_set(
    entries: list[tuple[str, str, str, int, str]] | tuple[tuple[str, str, str, int, str], ...],
) -> tuple[UUID, str]:
    """Exact identity of a run's predecessor outputs for the run-level M08 node.

    ``entries`` are ``(node_key, artifact_kind, artifact_id, version, checksum)``.
    The digest is order-independent and changes when any output changes, so M08
    can verify that what it reads is exactly what M01 handed over.
    """
    material = sorted(
        [str(key), str(kind), str(artifact_id), int(version), str(checksum)]
        for key, kind, artifact_id, version, checksum in entries
    )
    checksum = sha256(
        json.dumps(
            {"kind": RUN_OUTPUT_SET_KIND, "v": 1, "outputs": material},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    return UUID(hex=checksum[:32]), checksum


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
    "DOCUMENT_READER_MODULE",
    "QUALITY_NODE_KEY",
    "RUN_OUTPUT_SET_KIND",
    "SnapshotEdge",
    "SnapshotNode",
    "WorkflowSnapshot",
    "build_snapshot",
    "document_asset_ids",
    "extend_snapshot_with_embedding",
    "extend_snapshot_with_quality",
    "extend_snapshot_with_semantics",
    "quality_predecessors",
    "run_output_set",
    "select_m07_predecessor",
    "snapshot_checksum",
]
