"""Owner facts for the endpoints of an L3-M04 lineage page, read in one round trip.

Lineage edges name their endpoints by typed node ids (see ``domain.routing``). M04 catalogues
manifests, manifest entries (artifacts), source references and evidence pointers, so a lineage
page can carry each endpoint's exact version, checksum and state. Store objects (``l3:…``) and
the ``source:NOT_PROVIDED`` placeholder are not catalogued and therefore have no node.
"""

from __future__ import annotations

from typing import Any, cast

from sqlalchemy import String, and_, literal, or_, select, union_all
from sqlalchemy import cast as sql_cast
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from ...public.v1.lineage import LineageEdgeV1, LineageNodeV1
from .models import EVIDENCE, MANIFEST_ENTRIES, MANIFESTS, SOURCE_REFERENCES

#: Lineage node id prefix -> stored node type; lets reads use the typed lineage indexes.
_NODE_TYPES = (
    ("l2-artifact:", "L2_ARTIFACT"),
    ("m08-manifest:", "M08_MANIFEST"),
    ("source:", "SOURCE_REFERENCE"),
    ("evidence:", "EVIDENCE"),
    ("l3:", "L3_OBJECT"),
)
_NODE_STATES = frozenset({"VERIFIED", "PARTIAL", "MISSING", "REVOKED"})


def lineage_node_type(node_id: str) -> str | None:
    return next((kind for prefix, kind in _NODE_TYPES if node_id.startswith(prefix)), None)


def versioned_node(node_id: str, prefix: str) -> tuple[str, int] | None:
    """``<prefix><id>@<version>`` -> ``(id, version)``; ``None`` when not versioned."""
    if not node_id.startswith(prefix):
        return None
    identity, separator, version = node_id.removeprefix(prefix).rpartition("@")
    if not separator or not identity or not version.isdigit() or int(version) < 1:
        return None
    return identity, int(version)


def read_lineage_nodes(
    session: Session, organization_id: str, edges: tuple[LineageEdgeV1, ...]
) -> tuple[LineageNodeV1, ...]:
    endpoints = {node for edge in edges for node in (edge.from_id, edge.to_id)}
    manifests = {
        node: parsed
        for node in endpoints
        if (parsed := versioned_node(node, "m08-manifest:")) is not None
    }
    artifacts = {
        node: parsed
        for node in endpoints
        if (parsed := versioned_node(node, "l2-artifact:")) is not None
    }
    # An artifact is looked up as an entry of a manifest that governs it on this page (the
    # entry key starts with the manifest), never by a scan over every manifest.
    governed = sorted(
        {
            (artifacts[edge.from_id], manifests[edge.to_id])
            for edge in edges
            if edge.kind == "GOVERNED_BY_MANIFEST"
            and edge.from_id in artifacts
            and edge.to_id in manifests
        }
    )
    sources = sorted(
        node.removeprefix("source:")
        for node in endpoints
        if node.startswith("source:") and node != "source:NOT_PROVIDED"
    )
    evidence = sorted(
        node.removeprefix("evidence:") for node in endpoints if node.startswith("evidence:")
    )
    text = String(512)
    parts: list[Any] = []
    if manifests:
        parts.append(
            select(
                literal("MANIFEST", text).label("kind"),
                sql_cast(MANIFESTS.c.manifest_id, text).label("identity"),
                MANIFESTS.c.manifest_version.label("version"),
                sql_cast(MANIFESTS.c.manifest_checksum, text).label("checksum"),
                sql_cast(MANIFESTS.c.lifecycle, text).label("state"),
                sql_cast(MANIFESTS.c.scope_key, text).label("meta_a"),
                sql_cast(MANIFESTS.c.completeness, text).label("meta_b"),
                literal(None, text).label("meta_c"),
            ).where(
                MANIFESTS.c.organization_id == organization_id,
                or_(
                    *(
                        and_(
                            MANIFESTS.c.manifest_id == identity,
                            MANIFESTS.c.manifest_version == version,
                        )
                        for identity, version in sorted(set(manifests.values()))
                    )
                ),
            )
        )
    if governed:
        parts.append(
            select(
                literal("ARTIFACT", text).label("kind"),
                sql_cast(MANIFEST_ENTRIES.c.artifact_id, text).label("identity"),
                MANIFEST_ENTRIES.c.artifact_version.label("version"),
                sql_cast(MANIFEST_ENTRIES.c.artifact_checksum, text).label("checksum"),
                sql_cast(MANIFEST_ENTRIES.c.state, text).label("state"),
                sql_cast(MANIFEST_ENTRIES.c.group_kind, text).label("meta_a"),
                sql_cast(MANIFEST_ENTRIES.c.producer_module, text).label("meta_b"),
                sql_cast(MANIFEST_ENTRIES.c.manifest_id, text).label("meta_c"),
            ).where(
                MANIFEST_ENTRIES.c.organization_id == organization_id,
                or_(
                    *(
                        and_(
                            MANIFEST_ENTRIES.c.manifest_id == manifest[0],
                            MANIFEST_ENTRIES.c.manifest_version == manifest[1],
                            MANIFEST_ENTRIES.c.artifact_id == artifact[0],
                            MANIFEST_ENTRIES.c.artifact_version == artifact[1],
                        )
                        for artifact, manifest in governed
                    )
                ),
            )
        )
    if sources:
        parts.append(
            select(
                literal("SOURCE_REFERENCE", text).label("kind"),
                sql_cast(SOURCE_REFERENCES.c.source_reference_id, text).label("identity"),
                SOURCE_REFERENCES.c.reference_version.label("version"),
                sql_cast(SOURCE_REFERENCES.c.reference_checksum, text).label("checksum"),
                sql_cast(SOURCE_REFERENCES.c.provider, text).label("state"),
                sql_cast(SOURCE_REFERENCES.c.source_asset_id, text).label("meta_a"),
                literal(None, text).label("meta_b"),
                literal(None, text).label("meta_c"),
            ).where(
                SOURCE_REFERENCES.c.organization_id == organization_id,
                SOURCE_REFERENCES.c.source_reference_id.in_(sources),
            )
        )
    if evidence:
        parts.append(
            select(
                literal("EVIDENCE", text).label("kind"),
                sql_cast(EVIDENCE.c.evidence_id, text).label("identity"),
                EVIDENCE.c.evidence_version.label("version"),
                sql_cast(EVIDENCE.c.evidence_checksum, text).label("checksum"),
                sql_cast(EVIDENCE.c.state, text).label("state"),
                sql_cast(EVIDENCE.c.evidence_kind, text).label("meta_a"),
                sql_cast(EVIDENCE.c.support_role, text).label("meta_b"),
                sql_cast(EVIDENCE.c.source_reference_id, text).label("meta_c"),
            ).where(
                EVIDENCE.c.organization_id == organization_id,
                EVIDENCE.c.evidence_id.in_(evidence),
            )
        )
    if not parts:
        return ()
    statement = parts[0] if len(parts) == 1 else union_all(*parts)
    nodes: dict[str, LineageNodeV1] = {}
    for row in session.execute(statement).mappings().all():
        node = _node(row)
        # Several versions of one source/evidence id: keep the highest (deterministic).
        previous = nodes.get(node.public_id) if node is not None else None
        if node is not None and (previous is None or node.version > previous.version):
            nodes[node.public_id] = node
    return tuple(nodes[key] for key in sorted(nodes))


def _node(row: RowMapping) -> LineageNodeV1 | None:
    kind, identity = str(row["kind"]), str(row["identity"])
    version, checksum = int(row["version"]), row["checksum"]
    if version < 1 or not isinstance(checksum, str) or len(checksum) != 64:
        return None
    raw_state = str(row["state"] or "")
    metadata: dict[str, Any]
    if kind == "MANIFEST":
        public_id = f"m08-manifest:{identity}@{version}"
        state = "REVOKED" if raw_state == "REVOKED" else "VERIFIED"
        metadata = {"scope_key": row["meta_a"], "completeness": row["meta_b"]}
        metadata["lifecycle"] = raw_state
    elif kind == "ARTIFACT":
        public_id = f"l2-artifact:{identity}@{version}"
        state = "VERIFIED"
        metadata = {"group_kind": row["meta_a"], "producer_module": row["meta_b"]}
        metadata["entry_state"] = raw_state
    elif kind == "SOURCE_REFERENCE":
        public_id = f"source:{identity}"
        # A reference Layer 1 has not resolved is real but not yet locatable at its provider.
        state = "PARTIAL" if raw_state == "UNRESOLVED" else "VERIFIED"
        metadata = {"provider": raw_state, "source_asset_id": row["meta_a"]}
    else:
        public_id = f"evidence:{identity}"
        # REFERENCED: the evidence id was registered through the reference receipt of the job
        # that materialized the accepted manifest, i.e. the evidence root is proven to exist.
        # Its locator is a separate fact (``pointer_state``/locator) and is not implied.
        if raw_state == "REFERENCED":
            state = "VERIFIED"
        else:
            state = raw_state if raw_state in _NODE_STATES else "PARTIAL"
        metadata = {
            "evidence_kind": row["meta_a"],
            "support_role": row["meta_b"],
            "source_reference_id": row["meta_c"],
            "pointer_state": raw_state,
        }
    return LineageNodeV1(
        kind=cast(Any, kind),
        public_id=public_id,
        version=version,
        checksum=checksum,
        state=cast(Any, state),
        safe_metadata={key: value for key, value in metadata.items() if value is not None},
    )


__all__ = ["lineage_node_type", "read_lineage_nodes", "versioned_node"]
