"""Real L4-M06 ports over the public L3-M04 head-read and lineage-read V1 contracts.

Only ``data_platform.layer3_storage.m04_metadata_lineage.public.v1`` is imported. L3-M04 authorizes reads by
its own reviewed purpose (``ANALYTICS_READ``); the Layer 4 purpose stays with the M08 decision
and is mapped to that store purpose by configuration, never widened per request.

Snapshot authority
    L3-M04 publishes a head only from a COMPLETED receipt after every verifying store shows the
    manifest (head ⇒ visible). A CURRENT head is therefore receipt-attested by construction, and
    the serving head read carries the projection version each serving store exposes. PINNED
    access is verified against the current head only: historical heads are not readable yet, so
    an older pin is ``NOT_READY`` (never silently served from the current manifest).

Lineage
    One L3 read anchored on the referenced Layer 2 artifact (``BOTH`` directions) returns the
    governing manifest, source references, evidence pointers and the store materialization, with
    owner nodes. The chain is verified against the request binding (the artifact must be governed
    by the bound manifest with the exact artifact checksum) before completeness is decided.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from typing import Any, Literal

from data_platform.layer3_storage.m04_metadata_lineage.public.v1.head import (
    HeadReadRequestV1,
    HeadReadResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.lineage import (
    LineageEdgeV1,
    LineageNodeV1,
    LineageReadRequestV1,
    LineageReadResultV1,
    LineageSelectorV1,
)

from ..application.ports import AuthorityPortOutcome, LineagePortOutcome, LineagePortRequest
from ..domain.bindings import (
    CurrentIntent,
    PinnedIntent,
    SelectorMode,
    VerifiedSnapshotBinding,
)
from ..domain.completeness import EvidenceChain, decide_completeness
from ..domain.lineage import VerifiedLineageEdge, VerifiedLineageNode, validate_graph
from ..domain.references import ExactReference, ReferenceKind
from ..domain.values import AuthorizedContext, ExecutionBudget, VersionRef

LOGGER = logging.getLogger(__name__)

HeadReader = Callable[[HeadReadRequestV1], HeadReadResultV1]
LineageReader = Callable[[LineageReadRequestV1], LineageReadResultV1]

DEFAULT_STORE_PURPOSE = "ANALYTICS_READ"
_HEAD_STATUS = {
    "NOT_FOUND": "NOT_FOUND",
    "NOT_READY": "NOT_READY",
    "REVOKED": "REVOKED",
    "DENIED": "DENIED",
}
_NODE_KINDS: dict[str, ReferenceKind] = {
    "ARTIFACT": ReferenceKind.ARTIFACT,
    "MANIFEST": ReferenceKind.CATALOG_OBJECT,
    "SOURCE_REFERENCE": ReferenceKind.SOURCE_REFERENCE,
    "EVIDENCE": ReferenceKind.CITATION,
}
#: Edge kind -> the claim link code it proves once its target node is verified.
_LINK_CODES = {
    "GOVERNED_BY_MANIFEST": "MEMBERSHIP",
    "SOURCED_FROM": "SOURCE_REFERENCE",
    "SUPPORTED_BY": "EVIDENCE_ROOT",
}
RULE_PROFILE = VersionRef(
    "l4-m06-l3-m04-lineage-rules",
    1,
    hashlib.sha256(b"l4-m06-l3-m04-lineage-rules:v1").hexdigest(),
)
PRODUCER = VersionRef(
    "data-platform.l3.m04.lineage-read.v1",
    1,
    hashlib.sha256(b"data-platform.l3.m04.lineage-read.v1").hexdigest(),
)


def _safe_failure(operation: str, error: Exception) -> None:
    LOGGER.warning(
        "l4_m06_l3_m04_unavailable operation=%s error=%s", operation, type(error).__name__
    )


def _denied(error: Exception) -> bool:
    """L3-M04 refuses an unauthorized read with its public ``L3-M04-DENIED`` code."""
    return isinstance(error, PermissionError) or getattr(error, "code", None) == "L3-M04-DENIED"


def binding_ref(scope_key: str, manifest_id: str, manifest_version: int, receipt_id: str) -> str:
    material = f"{scope_key}\x00{manifest_id}\x00{manifest_version}\x00{receipt_id}"
    return "l3-m04-head:" + hashlib.sha256(material.encode()).hexdigest()[:32]


class L3M04SnapshotAuthority:
    """CURRENT/PINNED resolution, receipt attestation and release revalidation."""

    def __init__(
        self,
        read_head: HeadReader,
        *,
        store_purpose: str = DEFAULT_STORE_PURPOSE,
        correlation_id: str = "l4-m06-snapshot-authority",
    ) -> None:
        self._read_head = read_head
        self._purpose = store_purpose
        self._correlation = correlation_id

    def _head(
        self, context: AuthorizedContext, scope_key: str, expected_token: str | None = None
    ) -> HeadReadResultV1 | AuthorityPortOutcome:
        try:
            return self._read_head(
                HeadReadRequestV1(
                    organization_id=context.organization_id,
                    scope_key=scope_key,
                    correlation_id=self._correlation,
                    principal_id=context.principal_id,
                    purpose_code=self._purpose,
                    expected_head_token=expected_token,
                )
            )
        except Exception as error:
            if _denied(error):
                return AuthorityPortOutcome("DENIED", safe_detail_code="L3_M04_DENIED")
            _safe_failure("READ_HEAD", error)
            return AuthorityPortOutcome("STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE")

    @staticmethod
    def _binding(head: HeadReadResultV1, mode: SelectorMode) -> VerifiedSnapshotBinding | None:
        if (
            head.manifest_id is None
            or head.manifest_version is None
            or head.manifest_checksum is None
            or head.receipt_id is None
            or head.receipt_checksum is None
            or head.head_token is None
            or not head.store_projection_versions
        ):
            return None
        return VerifiedSnapshotBinding(
            binding_ref=binding_ref(
                head.scope_key, head.manifest_id, head.manifest_version, head.receipt_id
            ),
            organization_id=head.organization_id,
            scope_key=head.scope_key,
            selector_mode=mode,
            manifest_id=head.manifest_id,
            manifest_version=head.manifest_version,
            manifest_checksum=head.manifest_checksum,
            receipt_id=head.receipt_id,
            receipt_checksum=head.receipt_checksum,
            head_token=head.head_token,
            store_projection_versions=dict(head.store_projection_versions),
            attestation_ref=f"l3-m04-receipt:{head.receipt_id}",
        )

    def _outcome(self, head: HeadReadResultV1, mode: SelectorMode) -> AuthorityPortOutcome:
        if head.status != "CURRENT":
            return AuthorityPortOutcome(
                _HEAD_STATUS.get(head.status, "NOT_READY"),
                safe_detail_code=head.safe_error_code or f"L3_M04_HEAD_{head.status}",
            )
        binding = self._binding(head, mode)
        if binding is None:
            return AuthorityPortOutcome("NOT_READY", safe_detail_code="L3_M04_HEAD_INCOMPLETE")
        return AuthorityPortOutcome("SUCCEEDED", binding)

    def resolve_current(
        self, context: AuthorizedContext, intent: CurrentIntent, budget: ExecutionBudget
    ) -> AuthorityPortOutcome:
        del budget
        head = self._head(context, intent.scope_key, intent.expected_head_token)
        if isinstance(head, AuthorityPortOutcome):
            return head
        return self._outcome(head, SelectorMode.CURRENT)

    def verify_pinned(
        self, context: AuthorizedContext, intent: PinnedIntent, budget: ExecutionBudget
    ) -> AuthorityPortOutcome:
        del budget
        head = self._head(context, intent.scope_key)
        if isinstance(head, AuthorityPortOutcome):
            return head
        outcome = self._outcome(head, SelectorMode.PINNED_MANIFEST)
        binding = outcome.binding
        if binding is None:
            return outcome
        if (binding.manifest_id, binding.manifest_version) != (
            intent.manifest_id,
            intent.manifest_version,
        ):
            return AuthorityPortOutcome("NOT_READY", safe_detail_code="PINNED_HISTORY_NOT_READY")
        if binding.manifest_checksum != intent.manifest_checksum:
            return AuthorityPortOutcome("CHECKSUM_MISMATCH", safe_detail_code="PIN_CHECKSUM")
        return outcome

    def attest_receipt(
        self,
        context: AuthorizedContext,
        binding: VerifiedSnapshotBinding,
        budget: ExecutionBudget,
    ) -> AuthorityPortOutcome:
        """A served L3-M04 head is published only from a COMPLETED receipt (no extra read)."""
        del context, budget
        if not binding.attestation_ref.startswith("l3-m04-receipt:"):
            return AuthorityPortOutcome("RECEIPT_NOT_COMPLETED", safe_detail_code="NOT_A_HEAD")
        return AuthorityPortOutcome("SUCCEEDED", binding)

    def revalidate(
        self,
        context: AuthorizedContext,
        binding: VerifiedSnapshotBinding,
        budget: ExecutionBudget,
    ) -> AuthorityPortOutcome:
        del budget
        mode = SelectorMode(binding.selector_mode)
        head = self._head(context, binding.scope_key, binding.head_token)
        if isinstance(head, AuthorityPortOutcome):
            return head
        if head.status == "NOT_READY" and head.safe_error_code == "HEAD_TOKEN_MISMATCH":
            return AuthorityPortOutcome("RETRY_WHOLE_REQUEST", safe_detail_code="HEAD_MOVED")
        outcome = self._outcome(head, mode)
        if outcome.binding is None:
            return outcome
        return AuthorityPortOutcome("STILL_ELIGIBLE", outcome.binding)


class L3M04LineageReader:
    """Typed-reference resolution and one bounded L3-M04 lineage read per traced claim."""

    def __init__(
        self,
        read_lineage: LineageReader,
        *,
        store_purpose: str = DEFAULT_STORE_PURPOSE,
        page_limit: int = 100,
    ) -> None:
        self._read_lineage = read_lineage
        self._purpose = store_purpose
        self._page_limit = page_limit

    def resolve_reference(self, request: LineagePortRequest) -> LineagePortOutcome:
        """References come from a retriever over the same binding; L3 proves them on read."""
        if request.reference.artifact.public_id.strip() != request.reference.artifact.public_id:
            return LineagePortOutcome("REFERENCE_MISSING", safe_detail_code="ARTIFACT_ID_INVALID")
        return LineagePortOutcome("SUCCEEDED_COMPLETE")

    def read_lineage(self, request: LineagePortRequest) -> LineagePortOutcome:
        binding = request.binding
        artifact = request.reference.artifact
        anchor_id = f"l2-artifact:{artifact.public_id}@{artifact.version}"
        mode: Literal["CURRENT", "PINNED_MANIFEST"] = (
            "CURRENT" if binding.selector_mode is SelectorMode.CURRENT else "PINNED_MANIFEST"
        )
        try:
            result = self._read_lineage(
                LineageReadRequestV1(
                    organization_id=binding.organization_id,
                    correlation_id=f"l4-m06-lineage:{binding.binding_ref}"[:512],
                    principal_id=request.context.principal_id,
                    purpose_code=self._purpose,
                    selector=LineageSelectorV1(
                        mode=mode,
                        scope_key=binding.scope_key,
                        manifest_id=binding.manifest_id,
                        manifest_version=binding.manifest_version,
                        manifest_checksum=binding.manifest_checksum,
                        head_token=binding.head_token,
                    ),
                    anchor_kind="ARTIFACT",
                    anchor_id=anchor_id,
                    direction="BOTH",
                    limit=self._page_limit,
                    max_edges=request.budget.max_edges,
                )
            )
        except Exception as error:
            if _denied(error):
                return LineagePortOutcome("DENIED", safe_detail_code="L3_M04_DENIED")
            _safe_failure("READ_LINEAGE", error)
            return LineagePortOutcome("STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE")
        if result.status != "OK":
            status = "DENIED" if result.status == "DENIED" else "STORE_UNAVAILABLE"
            return LineagePortOutcome(status, safe_detail_code=result.safe_error_code)
        return build_chain(request, anchor_id, result)


def _ref(node: LineageNodeV1) -> ExactReference:
    return ExactReference(_NODE_KINDS[node.kind], node.public_id, node.version, node.checksum)


def build_chain(
    request: LineagePortRequest, anchor_id: str, result: LineageReadResultV1
) -> LineagePortOutcome:
    binding, reference = request.binding, request.reference
    if not result.edges:
        return LineagePortOutcome("REFERENCE_MISSING", safe_detail_code="NO_LINEAGE_FOR_ARTIFACT")
    nodes = {node.public_id: node for node in result.nodes if node.kind in _NODE_KINDS}
    artifact_node = nodes.get(anchor_id)
    if artifact_node is None:
        # No governing manifest on the page: the artifact is not in any catalogued manifest.
        return LineagePortOutcome("SNAPSHOT_MISMATCH", safe_detail_code="ARTIFACT_NOT_GOVERNED")
    if artifact_node.checksum != reference.artifact.checksum:
        return LineagePortOutcome("CHECKSUM_MISMATCH", safe_detail_code="ARTIFACT_CHECKSUM")
    manifest_id = f"m08-manifest:{binding.manifest_id}@{binding.manifest_version}"
    manifest_node = nodes.get(manifest_id)
    governed = any(
        edge.kind == "GOVERNED_BY_MANIFEST"
        and edge.from_id == anchor_id
        and edge.to_id == manifest_id
        and edge.state == "VERIFIED"
        for edge in result.edges
    )
    if not governed or manifest_node is None:
        return LineagePortOutcome("SNAPSHOT_MISMATCH", safe_detail_code="ARTIFACT_NOT_IN_BINDING")
    if manifest_node.checksum != binding.manifest_checksum:
        return LineagePortOutcome("CHECKSUM_MISMATCH", safe_detail_code="MANIFEST_CHECKSUM")
    if manifest_node.state == "REVOKED":
        return LineagePortOutcome("REVOKED", safe_detail_code="MANIFEST_REVOKED")

    anchor = reference.reference
    chain_nodes: dict[str, VerifiedLineageNode] = {}

    def add(ref: ExactReference, state: str) -> None:
        chain_nodes.setdefault(
            f"{ref.kind}:{ref.public_id}",
            VerifiedLineageNode(
                ref,
                PRODUCER,
                binding.organization_id,
                binding.scope_key,
                binding.manifest_id,
                state,
            ),
        )

    add(anchor, "VERIFIED")
    add(_ref(artifact_node), "VERIFIED")
    add(_ref(manifest_node), manifest_node.state)
    edges: list[VerifiedLineageEdge] = []
    verified = {"ARTIFACT", "ACCEPTED"}  # the entry exists only for accepted, applicable items
    optional_missing: set[str] = set()
    required_broken: set[str] = set()
    materialized = False
    relevant = sorted(
        (
            edge
            for edge in result.edges
            if edge.kind in _LINK_CODES or edge.kind == "MATERIALIZED_FROM"
        ),
        key=lambda item: (item.kind, item.edge_id),
    )
    for edge in relevant:
        if edge.kind == "MATERIALIZED_FROM":
            if edge.to_id != anchor_id or materialized or edge.state != "VERIFIED":
                continue
            materialized = True
            edges.append(_edge(edge, anchor, _ref(artifact_node)))
            continue
        if edge.from_id != anchor_id:
            continue
        if edge.kind == "GOVERNED_BY_MANIFEST" and edge.to_id != manifest_id:
            continue  # the artifact may also belong to other manifests; only the bound one counts
        target = nodes.get(edge.to_id)
        if edge.state != "VERIFIED" or target is None:
            if edge.required:
                required_broken.add(_LINK_CODES[edge.kind])
            elif edge.missing_reason:
                optional_missing.add(edge.missing_reason)
            continue
        add(_ref(target), target.state)
        edges.append(_edge(edge, _ref(artifact_node), _ref(target)))
        if target.state == "VERIFIED":
            verified.add(_LINK_CODES[edge.kind])
        else:
            optional_missing.add(f"{_LINK_CODES[edge.kind]}_{target.state}")
    if not materialized:
        optional_missing.add("STORE_MATERIALIZATION_NOT_OBSERVED")
    # A required link proven by at least one verified edge is satisfied.
    required_broken -= verified
    if len(edges) > request.budget.max_edges:
        edges = edges[: request.budget.max_edges]
        kept = {ref for edge in edges for ref in (edge.from_ref, edge.to_ref)}
        chain_nodes = {
            key: node
            for key, node in chain_nodes.items()
            if node.reference in kept or node.reference == anchor
        }
        optional_missing.add("LINEAGE_EDGES_TRUNCATED")
    node_tuple = tuple(chain_nodes.values())
    validate_graph(
        node_tuple,
        tuple(edges),
        organization_id=binding.organization_id,
        scope_key=binding.scope_key,
        manifest_id=binding.manifest_id,
        max_edges=request.budget.max_edges,
    )
    decision = decide_completeness(
        request.claim_kind,
        tuple(sorted(verified)),
        tuple(sorted(optional_missing)),
        tuple(sorted(required_broken)),
    )
    chain = EvidenceChain(
        chain_id="l4-m06-chain:"
        + hashlib.sha256(
            f"{binding.binding_ref}\x00{anchor.kind}\x00{anchor.public_id}\x00{anchor.version}"
            f"\x00{request.claim_kind}".encode()
        ).hexdigest()[:32],
        anchor=anchor,
        claim_kind=request.claim_kind,
        rule_profile=RULE_PROFILE,
        nodes=node_tuple,
        edges=tuple(edges),
        locator=None,
        decision=decision,
    )
    status = (
        "SUCCEEDED_COMPLETE" if decision.completeness.value == "COMPLETE" else ("SUCCEEDED_PARTIAL")
    )
    return LineagePortOutcome(status, (chain,))


def _edge(edge: LineageEdgeV1, source: ExactReference, target: ExactReference) -> Any:
    return VerifiedLineageEdge(
        edge.edge_id,
        edge.kind,
        source,
        target,
        edge.checksum,
        edge.required,
        edge.state,
        edge.missing_reason,
    )


__all__ = [
    "DEFAULT_STORE_PURPOSE",
    "L3M04LineageReader",
    "L3M04SnapshotAuthority",
    "binding_ref",
    "build_chain",
]
