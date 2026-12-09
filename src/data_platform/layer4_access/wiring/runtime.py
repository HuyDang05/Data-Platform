"""Compose the L4-M01 dependencies from the Layer 3 runtime and the owner policy file.

Only capabilities with a real producer are wired: STRUCTURED (L3-M01), LINEAGE (L3-M04) and, when
the L3-M02 vector store and the L2-M07 query-preparation port are both present, LEXICAL/DENSE
(L4-M04), and GRAPH (L4-M05 over L3-M03) when the graph store is AVAILABLE. A capability that
is absent is never offered to the planner, so a question that needs it fails closed instead of
degrading silently. Quota and audit are process-local
development adapters (bounded window; safe structured log) until their owners publish targets.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from data_platform.layer4_access.m01_unified_access.application import ExecuteDependencies
from data_platform.layer4_access.m01_unified_access.domain.requests import VerifiedPrincipal
from data_platform.layer4_access.m01_unified_access.infrastructure.identity import (
    RequestContextIdentityAdapter,
)
from data_platform.layer4_access.m01_unified_access.infrastructure.readiness import (
    ReadinessRecord,
    StaticReadinessRegistry,
)
from data_platform.layer4_access.m01_unified_access.ports.quota import QuotaReservation
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeAccessAuditMetadataV1
from data_platform.layer4_access.m02_retrieval_planner.composition import build_retrieval_planner
from data_platform.layer4_access.m03_structured_retriever.composition import (
    build_structured_retriever,
)
from data_platform.layer4_access.m03_structured_retriever.infrastructure.l3_curated import (
    L3CuratedReadAdapter,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.composition import (
    build_metadata_lineage_retriever,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure import (
    L3M04LineageReader,
    L3M04SnapshotAuthority,
)
from data_platform.layer4_access.m07_context_evidence_composer.composition import (
    build_context_evidence_composer,
)
from data_platform.layer4_access.m08_access_policy.infrastructure import FilePolicyCatalog

from .composition import M07ComposerPort
from .graph import GraphBranch
from .identity import EntityResolver
from .labels import EntityLabeler
from .policy import FilePolicyPort
from .retrieval import Layer4RetrieverRegistry, LineageBranch, StructuredBranch
from .semantic import SemanticBranch, ServingProfileReader
from .snapshots import M06SnapshotPort

LOGGER = logging.getLogger("data_platform.layer4_access.audit")
CHECKPOINT = "CP03-LOCAL-REAL-LANE-2026-11-23"


class UtcClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class SystemRuntime:
    def now(self) -> datetime:
        return datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()

    def cancelled(self) -> bool:
        return False


class SlidingWindowQuota:
    """Per-principal request quota over a sliding window (single process, no persistence)."""

    def __init__(self, limit: int = 60, window_seconds: float = 60.0) -> None:
        self._limit = limit
        self._window = window_seconds
        self._calls: dict[str, deque[float]] = defaultdict(deque)

    async def reserve(self, principal: VerifiedPrincipal) -> QuotaReservation:
        now = time.monotonic()
        calls = self._calls[f"{principal.organization_id}:{principal.principal_id}"]
        while calls and now - calls[0] > self._window:
            calls.popleft()
        if len(calls) >= self._limit:
            retry = max(1, int(self._window - (now - calls[0])))
            return QuotaReservation("quota", accepted=False, retry_after_seconds=retry)
        calls.append(now)
        return QuotaReservation(f"quota:{len(calls)}", accepted=True)


_SAFE_AUDIT_FIELDS = frozenset(
    {
        "event_id",
        "request_id",
        "correlation_id",
        "principal_id",
        "organization_id",
        "purpose",
        "policy_decision_id",
        "policy_checksum",
        "snapshot_refs",
        "modalities",
        "outcome",
        "duration_ms",
        "mask_count",
        "denial_reason_code",
        "occurred_at",
    }
)


class SafeLogAudit:
    """Acknowledged audit as a structured log line of the safe audit projection only.

    The newest ``capacity`` safe projections also stay in a bounded ring so the Layer 5 audit
    explorer can show Layer 4 access events. With a ``journal`` file every safe projection is
    also appended there (one JSON line, flushed before the request is acknowledged) and the
    ring is reloaded from it at start, so the history survives a restart. The journal holds
    exactly the safe projection (no question text, values or evidence) and is compacted to
    the newest ``capacity`` lines once it outgrows ``journal_max_bytes``.
    """

    def __init__(
        self,
        capacity: int = 500,
        *,
        journal: Path | None = None,
        journal_max_bytes: int = 5 * 1024 * 1024,
    ) -> None:
        self._recent: deque[dict[str, Any]] = deque(maxlen=capacity)
        self._journal = journal
        self._journal_max_bytes = journal_max_bytes
        self._lock = threading.Lock()
        if journal is not None:
            journal.parent.mkdir(parents=True, exist_ok=True)
            self._recent.extend(self._load(journal))

    def _load(self, journal: Path) -> list[dict[str, Any]]:
        if not journal.is_file():
            return []
        items: list[dict[str, Any]] = []
        for line in journal.read_text(encoding="utf-8").splitlines():
            try:
                value = json.loads(line)
            except ValueError:
                continue  # a torn last line after a crash is skipped, never fatal
            if isinstance(value, dict):
                items.append({k: v for k, v in value.items() if k in _SAFE_AUDIT_FIELDS})
        return items

    def _record(self, projection: dict[str, Any]) -> None:
        # One lock for the ring and the journal: compaction iterates the ring.
        with self._lock:
            self._recent.append(projection)
            if self._journal is None:
                return
            with self._journal.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(projection, separators=(",", ":"), sort_keys=True) + "\n")
                stream.flush()
            if self._journal.stat().st_size > self._journal_max_bytes:
                lines = [
                    json.dumps(item, separators=(",", ":"), sort_keys=True) for item in self._recent
                ]
                temporary = self._journal.with_suffix(".tmp")
                temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
                os.replace(temporary, self._journal)

    async def append_and_acknowledge(self, event: KnowledgeAccessAuditMetadataV1) -> None:
        LOGGER.info(
            "l4_knowledge_access %s",
            event.model_dump_json(
                include=set(_SAFE_AUDIT_FIELDS - {"modalities", "duration_ms", "occurred_at"})
            ),
        )
        projection = event.model_dump(mode="json", include=set(_SAFE_AUDIT_FIELDS))
        # Acknowledged only after the journal line is flushed (a failure fails the request).
        await asyncio.to_thread(self._record, projection)

    def recent(self, organization_id: str, limit: int = 200) -> list[dict[str, Any]]:
        """Newest-first safe audit projections of one organization (in-process only)."""
        with self._lock:
            snapshot = list(self._recent)
        items = [item for item in snapshot if item.get("organization_id") == organization_id]
        return list(reversed(items))[: max(0, limit)]


@dataclass(frozen=True, slots=True)
class Layer4Wiring:
    dependencies: ExecuteDependencies
    readiness: StaticReadinessRegistry
    catalog: FilePolicyCatalog

    def enable_graph(self, knowledge_graph: Any) -> None:
        """Attach a graph that became available after start-up (retriever, readiness, planner)."""
        deps = self.dependencies
        cast(Any, deps.retrievers).register_graph(GraphBranch(knowledge_graph))
        self.readiness.update("graph", ReadinessRecord(True, "1.0", CHECKPOINT))
        # Last: once the planner accepts graph questions, the retriever is already in place.
        cast(Any, deps.planner).enable_graph(
            build_retrieval_planner(current_graph_token_compatible=True)
        )


def build_layer4_dependencies(
    layer3_composition: Any,
    policy_file: Path,
    query_preparation: Any | None = None,
    *,
    audit_journal: Path | None = None,
) -> Layer4Wiring:
    """Wire M01 over a composed Layer 3 runtime (``Layer3Runtime.composition``).

    ``query_preparation`` is the L2-M07 ``QueryPreparationPortV2``; without it (or without the
    L3-M02 vector store) text questions fail closed.
    """
    metadata = getattr(layer3_composition, "metadata_lineage", None)
    curated = getattr(layer3_composition, "curated_store", None)
    serving_head = getattr(metadata, "resolve_serving_head", None)
    read_lineage = getattr(metadata, "read_lineage", None)
    if serving_head is None or read_lineage is None or curated is None:
        raise ValueError("Layer 4 needs the L3-M04 catalog and the L3-M01 curated store")
    catalog = FilePolicyCatalog.load(policy_file)
    purpose = catalog.store_access.store_purpose
    clock = UtcClock()
    authority = build_metadata_lineage_retriever(
        authority_enabled=True,
        revalidation_enabled=True,
        lineage_enabled=True,
        snapshot_authority=L3M04SnapshotAuthority(serving_head.execute, store_purpose=purpose),
        lineage=L3M04LineageReader(read_lineage.execute, store_purpose=purpose),
    )
    structured = build_structured_retriever(
        L3CuratedReadAdapter(curated.read, accepted_producer_contract=True),
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        l3_contract_accepted=True,
    )
    vector = getattr(layer3_composition, "vector_index", None)
    semantic: SemanticBranch | None = None
    text_profiles: ServingProfileReader | None = None
    if vector is not None and query_preparation is not None:
        semantic = SemanticBranch(vector.search, query_preparation)
        text_profiles = ServingProfileReader(vector.search, query_preparation)
    knowledge_graph = getattr(layer3_composition, "knowledge_graph", None)
    graph: GraphBranch | None = None
    if knowledge_graph is not None and getattr(knowledge_graph, "status", None) == "AVAILABLE":
        graph = GraphBranch(knowledge_graph)
    dependencies = ExecuteDependencies(
        identity=RequestContextIdentityAdapter(),
        quota=SlidingWindowQuota(),
        policy=FilePolicyPort(catalog, clock),
        heads=M06SnapshotPort(authority),
        planner=_planner(
            clock,
            text_profiles,
            graph_enabled=graph is not None,
            resolver=EntityResolver(curated.read),
        ),
        retrievers=Layer4RetrieverRegistry(
            StructuredBranch(structured), LineageBranch(authority), semantic, graph
        ),
        composer=M07ComposerPort(
            build_context_evidence_composer(enabled=True), labeler=EntityLabeler(curated.read)
        ),
        audit=SafeLogAudit(journal=audit_journal),
        runtime=SystemRuntime(),
    )
    ready = ReadinessRecord(True, "1.0", CHECKPOINT)
    readiness = StaticReadinessRegistry(
        {
            "structured": ready,
            "lineage": ready,
            "policy": ready,
            "semantic": ready if semantic is not None else ReadinessRecord(False),
            "graph": ready if graph is not None else ReadinessRecord(False),
        }
    )
    return Layer4Wiring(dependencies, readiness, catalog)


def _planner(
    clock: UtcClock,
    text_profiles: ServingProfileReader | None,
    *,
    graph_enabled: bool,
    resolver: EntityResolver,
) -> Any:
    from .planning import M02PlannerPort

    # L4-M05 now sends the manifest checksum L3-M03 binds CURRENT reads to (not the M04 head
    # token), which is the compatibility M02 gates CURRENT graph planning on.
    return M02PlannerPort(
        build_retrieval_planner(current_graph_token_compatible=graph_enabled),
        clock,
        text_profiles,
        graph_enabled=graph_enabled,
        resolver=resolver,
    )


__all__ = ["Layer4Wiring", "SafeLogAudit", "SlidingWindowQuota", "build_layer4_dependencies"]
