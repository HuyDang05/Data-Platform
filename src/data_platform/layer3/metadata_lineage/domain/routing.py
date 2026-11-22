"""Framework-free route planning: which Layer 3 stores materialize each M08 group.

One accepted, applicable manifest entry fans out to one route per owning store. Routes, job
references and declared lineage edges are deterministic, so replaying a planning batch converges.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from hashlib import sha256
from typing import Literal

from .jobs import EntryState, JobState
from .manifests import canonical_hash

StoreModule = Literal["L3-M01", "L3-M02", "L3-M03"]
STORE_MODULES: tuple[StoreModule, ...] = ("L3-M01", "L3-M02", "L3-M03")

#: M08 group → Layer 3 stores. M05 entities/relations land in the curated store and the graph.
#: M06 semantics stay curated-only: the graph projects them only through an approved, active
#: semantic mapping (none exists yet), and M05 already supplies every typed graph relation.
STORE_FANOUT: dict[str, tuple[StoreModule, ...]] = {
    "NORMALIZED_TEXT": ("L3-M01",),
    "NORMALIZED_RECORDS": ("L3-M01",),
    "ENTITY_RESOLUTION": ("L3-M01", "L3-M03"),
    "SEMANTIC_ARTIFACTS": ("L3-M01",),
    "CHUNK_SETS": ("L3-M02",),
    "EMBEDDING_SETS": ("L3-M02",),
}
GROUP_PRODUCER: dict[str, str] = {
    "NORMALIZED_TEXT": "L2-M04",
    "NORMALIZED_RECORDS": "L2-M04",
    "ENTITY_RESOLUTION": "L2-M05",
    "SEMANTIC_ARTIFACTS": "L2-M06",
    "CHUNK_SETS": "L2-M07",
    "EMBEDDING_SETS": "L2-M07",
}
#: Collection-level groups that legitimately carry no per-entry source reference.
SOURCELESS_GROUPS = frozenset({"EMBEDDING_SETS"})
EMPTY_ROOT = canonical_hash("L3-M04-EMPTY-ROOT-V1", [])

EntryKey = tuple[str, str, int]


class RouteState(StrEnum):
    PLANNED = "PLANNED"
    QUEUED = "QUEUED"
    DISPATCHED = "DISPATCHED"
    VERIFIED = "VERIFIED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"


PENDING_ROUTE_STATES = frozenset({RouteState.PLANNED, RouteState.QUEUED, RouteState.DISPATCHED})


class JobPhase(StrEnum):
    PLANNING = "PLANNING"
    ISSUING = "ISSUING"
    DISPATCHING = "DISPATCHING"
    WAITING = "WAITING"
    DONE = "DONE"


#: Phases in which the coordinator (not store results) still owes work.
COORDINATOR_PHASES = frozenset({JobPhase.PLANNING, JobPhase.ISSUING, JobPhase.DISPATCHING})


class JobOutcome(StrEnum):
    WAITING = "WAITING"
    COMPLETED = "COMPLETED"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    EXHAUSTED = "EXHAUSTED"


@dataclass(frozen=True, slots=True)
class CoordinatedJob:
    job_id: str
    organization_id: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    scope_key: str
    state: JobState
    phase: JobPhase
    attempt: int
    planned_entry_count: int
    lifecycle: str
    completeness: Literal["COMPLETE", "PARTIAL"]
    manifest_lineage_root: str
    entry_root: str


@dataclass(frozen=True, slots=True)
class EntryRecord:
    group_kind: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    accepted: bool
    applicable: bool
    producer_module: str | None = None
    source_reference_ids: tuple[str, ...] = ()
    evidence_reference_ids: tuple[str, ...] = ()

    @property
    def key(self) -> EntryKey:
        return (self.group_kind, self.artifact_id, self.artifact_version)


@dataclass(frozen=True, slots=True)
class RouteRecord:
    route_key: str
    job_id: str
    store_module: str
    group_kind: str
    producer_module: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    state: RouteState
    attempt: int
    item_count: int | None = None
    item_root: str | None = None
    source_reference_ids: tuple[str, ...] = ()

    @property
    def entry_key(self) -> EntryKey:
        return (self.group_kind, self.artifact_id, self.artifact_version)


@dataclass(frozen=True, slots=True)
class PlannedReference:
    reference_id: str
    kind: Literal["SOURCE", "EVIDENCE", "ARTIFACT"]
    declared: bool = True


@dataclass(frozen=True, slots=True)
class PlannedEdge:
    edge_id: str
    kind: str
    from_type: str
    from_id: str
    to_type: str
    to_id: str
    assertion_class: Literal["DECLARED", "OBSERVED"]
    required: bool
    state: Literal["VERIFIED", "BROKEN"]
    missing_reason: str | None
    checksum: str


@dataclass(frozen=True, slots=True)
class PlanBatch:
    routes: tuple[RouteRecord, ...]
    references: tuple[PlannedReference, ...]
    edges: tuple[PlannedEdge, ...]
    omitted: tuple[EntryKey, ...]
    entry_count: int


def target_stores(group_kind: str) -> tuple[StoreModule, ...]:
    try:
        return STORE_FANOUT[group_kind]
    except KeyError as error:
        raise ValueError("UNKNOWN_GROUP_KIND") from error


def producer_for(group_kind: str, declared: str | None) -> str:
    expected = GROUP_PRODUCER[group_kind]
    if declared is not None and declared != expected:
        raise ValueError("PRODUCER_GROUP_MISMATCH")
    return expected


def route_key(job_id: str, store_module: str, entry: EntryKey) -> str:
    return canonical_hash("L3-M04-ROUTE-V1", (job_id, store_module, *entry))


def artifact_node(artifact_id: str, version: int) -> str:
    return f"l2-artifact:{artifact_id}@{version}"


def store_object_node(store_module: str, group_kind: str, artifact_id: str, version: int) -> str:
    return f"l3:{store_module}:{group_kind}:{artifact_id}@{version}"


def lineage_edge(
    organization_id: str,
    kind: str,
    from_ref: tuple[str, str],
    to_ref: tuple[str, str],
    *,
    assertion_class: Literal["DECLARED", "OBSERVED"],
    required: bool,
    missing_reason: str | None = None,
) -> PlannedEdge:
    (from_type, from_id), (to_type, to_id) = from_ref, to_ref
    state: Literal["VERIFIED", "BROKEN"] = "BROKEN" if missing_reason else "VERIFIED"
    edge_id = canonical_hash("L3-M04-EDGE-ID-V1", (organization_id, kind, from_id, to_id))
    checksum = canonical_hash(
        "L3-M04-EDGE-V1",
        (edge_id, kind, from_type, from_id, to_type, to_id, required, state, missing_reason),
    )
    return PlannedEdge(
        edge_id,
        kind,
        from_type,
        from_id,
        to_type,
        to_id,
        assertion_class,
        required,
        state,
        missing_reason,
        checksum,
    )


def plan_entries(
    job: CoordinatedJob,
    entries: tuple[EntryRecord, ...],
    disabled_stores: frozenset[str] = frozenset(),
    unrouted: frozenset[EntryKey] = frozenset(),
) -> PlanBatch:
    """Fan entries out to store routes and declare their references and lineage.

    ``disabled_stores`` are stores this deployment deliberately does not run: they get
    no route, so the job's receipt reports them ``NOT_APPLICABLE``. ``unrouted`` entries are
    planned (references, lineage, accounting) but materialized by no store: e.g. relationship
    claims that only re-state an L2-M05 relation already curated and graphed.
    """
    routes: list[RouteRecord] = []
    references: dict[str, PlannedReference] = {}
    edges: dict[str, PlannedEdge] = {}
    omitted: list[EntryKey] = []
    manifest_ref = ("M08_MANIFEST", f"m08-manifest:{job.manifest_id}@{job.manifest_version}")
    for entry in entries:
        if job.lifecycle != "PUBLISHED" or not (entry.accepted and entry.applicable):
            omitted.append(entry.key)
            continue
        producer = producer_for(entry.group_kind, entry.producer_module)
        routes.extend(
            RouteRecord(
                route_key(job.job_id, store, entry.key),
                job.job_id,
                store,
                entry.group_kind,
                producer,
                entry.artifact_id,
                entry.artifact_version,
                entry.artifact_checksum,
                RouteState.PLANNED,
                job.attempt,
            )
            for store in target_stores(entry.group_kind)
            if store not in disabled_stores and entry.key not in unrouted
        )
        artifact_ref = ("L2_ARTIFACT", artifact_node(entry.artifact_id, entry.artifact_version))
        references.setdefault(entry.artifact_id, PlannedReference(entry.artifact_id, "ARTIFACT"))
        planned = [
            lineage_edge(
                job.organization_id,
                "GOVERNED_BY_MANIFEST",
                artifact_ref,
                manifest_ref,
                assertion_class="DECLARED",
                required=True,
            )
        ]
        for source_id in entry.source_reference_ids:
            references.setdefault(source_id, PlannedReference(source_id, "SOURCE"))
            planned.append(
                lineage_edge(
                    job.organization_id,
                    "SOURCED_FROM",
                    artifact_ref,
                    ("SOURCE_REFERENCE", f"source:{source_id}"),
                    assertion_class="DECLARED",
                    required=True,
                )
            )
        if not entry.source_reference_ids and entry.group_kind not in SOURCELESS_GROUPS:
            planned.append(
                lineage_edge(
                    job.organization_id,
                    "SOURCED_FROM",
                    artifact_ref,
                    ("SOURCE_REFERENCE", "source:NOT_PROVIDED"),
                    assertion_class="DECLARED",
                    required=False,
                    missing_reason="SOURCE_REFERENCE_NOT_PROVIDED",
                )
            )
        for evidence_id in entry.evidence_reference_ids:
            references.setdefault(evidence_id, PlannedReference(evidence_id, "EVIDENCE"))
            planned.append(
                lineage_edge(
                    job.organization_id,
                    "SUPPORTED_BY",
                    artifact_ref,
                    ("EVIDENCE", f"evidence:{evidence_id}"),
                    assertion_class="DECLARED",
                    required=False,
                )
            )
        for edge in planned:
            edges.setdefault(edge.edge_id, edge)
    return PlanBatch(
        tuple(routes),
        tuple(references.values()),
        tuple(edges.values()),
        tuple(omitted),
        len(entries),
    )


def materialized_edge(organization_id: str, route: RouteRecord) -> PlannedEdge:
    return lineage_edge(
        organization_id,
        "MATERIALIZED_FROM",
        (
            "L3_OBJECT",
            store_object_node(
                route.store_module, route.group_kind, route.artifact_id, route.artifact_version
            ),
        ),
        ("L2_ARTIFACT", artifact_node(route.artifact_id, route.artifact_version)),
        assertion_class="OBSERVED",
        required=True,
    )


class StreamingRoot:
    """Root over a strictly increasing stream of strings without holding the whole set."""

    def __init__(self, domain: str) -> None:
        self._digest = sha256(domain.encode() + b"\0")
        self._last: str | None = None
        self.count = 0

    def add(self, value: str) -> None:
        if self._last is not None and value <= self._last:
            raise ValueError("ROOT_INPUT_NOT_SORTED_UNIQUE")
        encoded = value.encode()
        self._digest.update(len(encoded).to_bytes(4, "big") + encoded)
        self._last = value
        self.count += 1

    def extend(self, values: Iterable[str]) -> "StreamingRoot":
        for value in values:
            self.add(value)
        return self

    def hexdigest(self) -> str:
        return self._digest.hexdigest()


def evaluate_routes(states: Iterable[RouteState], attempt: int, max_attempts: int) -> JobOutcome:
    values = set(states)
    if values & PENDING_ROUTE_STATES:
        return JobOutcome.WAITING
    if RouteState.FAILED_INTEGRITY in values:
        return JobOutcome.FAILED_INTEGRITY
    if RouteState.FAILED_RETRYABLE in values:
        return JobOutcome.EXHAUSTED if attempt + 1 >= max_attempts else JobOutcome.FAILED_RETRYABLE
    return JobOutcome.COMPLETED


def entry_state_for(states: Iterable[RouteState]) -> EntryState:
    values = set(states)
    if values and values == {RouteState.VERIFIED}:
        return EntryState.INDEXED
    if RouteState.FAILED_INTEGRITY in values:
        return EntryState.FAILED_INTEGRITY
    if RouteState.FAILED_RETRYABLE in values:
        return EntryState.FAILED_RETRYABLE
    return EntryState.PENDING


#: A group whose routes are dispatched only once no route of its prerequisite group in the same
#: job is pending: M02 embedding rows bind to chunk rows M02 must already hold.
ROUTE_PREREQUISITES: dict[str, str] = {"EMBEDDING_SETS": "CHUNK_SETS"}


def held_groups(pending_groups: Iterable[str]) -> frozenset[str]:
    """Groups that must stay PLANNED while their prerequisite group still has pending routes."""
    pending = set(pending_groups)
    return frozenset(
        group for group, prerequisite in ROUTE_PREREQUISITES.items() if prerequisite in pending
    )


def has_releasable_routes(routes: Iterable[RouteRecord]) -> bool:
    """A WAITING job holds PLANNED routes that are no longer blocked by a prerequisite."""
    values = tuple(routes)
    held = held_groups(route.group_kind for route in values if route.state in PENDING_ROUTE_STATES)
    return any(
        route.state == RouteState.PLANNED and route.group_kind not in held for route in values
    )


def retry_delay(attempt: int) -> timedelta:
    return timedelta(seconds=min(60 * 2**attempt, 3600))


__all__ = [
    "COORDINATOR_PHASES",
    "EMPTY_ROOT",
    "GROUP_PRODUCER",
    "PENDING_ROUTE_STATES",
    "ROUTE_PREREQUISITES",
    "SOURCELESS_GROUPS",
    "STORE_FANOUT",
    "STORE_MODULES",
    "CoordinatedJob",
    "EntryKey",
    "EntryRecord",
    "JobOutcome",
    "JobPhase",
    "PlanBatch",
    "PlannedEdge",
    "PlannedReference",
    "RouteRecord",
    "RouteState",
    "StoreModule",
    "StreamingRoot",
    "artifact_node",
    "entry_state_for",
    "evaluate_routes",
    "has_releasable_routes",
    "held_groups",
    "lineage_edge",
    "materialized_edge",
    "plan_entries",
    "producer_for",
    "retry_delay",
    "route_key",
    "store_object_node",
    "target_stores",
]
