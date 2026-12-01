"""Capability-gated composition for the L3-M04 catalog authority.

No session outlives one call: request-style use cases run through ``TransactionalUseCase`` (open,
execute, commit/rollback, close) and coordination use cases take a unit-of-work factory that opens
one short transaction per batch. The composition is therefore safe to share between Celery tasks
and FastAPI worker threads.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from sqlalchemy.orm import Session, sessionmaker

from .application.commands import (
    ApplyManifestLifecycle,
    CoordinateMaterialization,
    CoordinationSettings,
    ProcessResyncRequests,
    PublishHeads,
    PublishOutbox,
    ReconcileJobs,
    RecordRouteResult,
    RecordRouteResults,
    RegisterManifest,
    ResyncManifest,
    SyncPublishedManifests,
)
from .application.commands.coordinate import RoutePublisher
from .application.commands.resolve_sources import ResolveSourceReferences
from .application.queries import ReadLineage, ReadStatus, ResolveHead, ResolveServingHead
from .infrastructure.audit import InMemoryMetrics, SafeAuditLogger
from .infrastructure.authority import CatalogAuthorityClient
from .infrastructure.db.coordination import SqlCatalogUnitOfWork, SqlCoordinationRepository
from .infrastructure.db.cursors import SignedCursorCodec
from .infrastructure.db.runtime import CatalogRuntime
from .infrastructure.db.source_references import SqlSourceReferenceStore
from .ports.audit import AuditSink, Authorizer, MetricsSink
from .ports.manifest_reader import ManifestFeed, ManifestReader
from .ports.source_provenance import SourceProvenanceResolver
from .ports.store_writers import StoreWriter
from .public.v1.visibility import StoreVisibilityV1

MetadataLineageStatus = Literal[
    "NOT_CONFIGURED",
    "NOT_MIGRATED",
    "WAITING_FOR_DEPENDENCY",
    "DEGRADED",
    "AVAILABLE",
]


class _Executable(Protocol):
    def execute(self, *args: Any, **kwargs: Any) -> Any: ...


class TransactionalUseCase:
    """Run one use case per call inside its own session and transaction."""

    def __init__(
        self,
        sessions: Callable[[], Session],
        build: Callable[[SqlCoordinationRepository], _Executable],
        cursor_codec: SignedCursorCodec | None = None,
    ) -> None:
        self._sessions = sessions
        self._build = build
        self._codec = cursor_codec

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        session = self._sessions()
        try:
            result = self._build(SqlCoordinationRepository(session, self._codec)).execute(
                *args, **kwargs
            )
            session.commit()
            return result
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()


@dataclass(slots=True)
class MetadataLineageComposition:
    status: MetadataLineageStatus
    sessions: sessionmaker[Session] | None = None
    register_manifest: Any = None
    resolve_head: Any = None
    resolve_serving_head: Any = None
    read_lineage: Any = None
    read_status: Any = None
    resync_manifest: Any = None
    coordinate: CoordinateMaterialization | None = None
    record_route_result: RecordRouteResult | None = None
    record_route_results: RecordRouteResults | None = None
    reconcile: ReconcileJobs | None = None
    publish_outbox: PublishOutbox | None = None
    apply_lifecycle: ApplyManifestLifecycle | None = None
    #: ``None`` until an owner manifest feed (L2-M08 cursor) is composed.
    sync_manifests: SyncPublishedManifests | None = None
    process_resyncs: ProcessResyncRequests | None = None
    publish_heads: PublishHeads | None = None
    authority: CatalogAuthorityClient | None = None
    manifest_reader: ManifestReader | None = None
    store_writers: tuple[StoreWriter, ...] = ()
    audit: AuditSink | None = None
    metrics: MetricsSink | None = None
    settings: CoordinationSettings | None = None
    #: ``None`` until Layer 1 provenance is wired (sources then stay UNRESOLVED / PARTIAL).
    resolve_sources: ResolveSourceReferences | None = None


def compose_metadata_lineage(
    runtime: CatalogRuntime,
    *,
    manifest_reader: ManifestReader | None,
    authorizer: Authorizer | None,
    cursor_signing_key: bytes | None = None,
    route_publisher: RoutePublisher | None = None,
    manifest_feed: ManifestFeed | None = None,
    store_visibility: Sequence[StoreVisibilityV1] = (),
    store_health: dict[str, Any] | None = None,
    store_writers: tuple[StoreWriter, ...] = (),
    audit: AuditSink | None = None,
    metrics: MetricsSink | None = None,
    settings: CoordinationSettings | None = None,
    unrouted_entries: Any | None = None,
    source_provenance: SourceProvenanceResolver | None = None,
) -> MetadataLineageComposition:
    if runtime.capability != "AVAILABLE" or runtime.sessions is None:
        return MetadataLineageComposition(runtime.capability)
    if manifest_reader is None or authorizer is None or cursor_signing_key is None:
        return MetadataLineageComposition("WAITING_FOR_DEPENDENCY")
    sessions = runtime.sessions
    codec = SignedCursorCodec(cursor_signing_key)
    reader, allow = manifest_reader, authorizer
    coordination = settings or CoordinationSettings()
    unit_of_work = SqlCatalogUnitOfWork(sessions, codec)

    def transactional(build: Callable[[SqlCoordinationRepository], Any]) -> Any:
        return TransactionalUseCase(sessions, build, codec)

    register = transactional(lambda repo: RegisterManifest(reader, repo))
    health = store_health if store_health is not None else {}  # live: filled by the runtime
    lifecycle = ApplyManifestLifecycle(unit_of_work)
    return MetadataLineageComposition(
        "AVAILABLE",
        sessions=sessions,
        register_manifest=register,
        resolve_head=transactional(lambda repo: ResolveHead(repo, allow)),
        # Head + serving store projection versions (the CURRENT tuple Layer 4 readers present).
        resolve_serving_head=ResolveServingHead(
            transactional(lambda repo: ResolveHead(repo, allow)).execute, store_visibility
        ),
        read_lineage=transactional(lambda repo: ReadLineage(repo, allow)),
        read_status=transactional(lambda repo: ReadStatus(repo, allow, "AVAILABLE", health)),
        resync_manifest=transactional(lambda repo: ResyncManifest(repo, allow)),
        coordinate=CoordinateMaterialization(
            unit_of_work, coordination, unrouted_entries=unrouted_entries
        ),
        record_route_result=RecordRouteResult(unit_of_work, coordination),
        record_route_results=RecordRouteResults(unit_of_work, coordination),
        reconcile=ReconcileJobs(unit_of_work, coordination),
        publish_outbox=PublishOutbox(unit_of_work, route_publisher, coordination),
        apply_lifecycle=lifecycle,
        sync_manifests=(
            None
            if manifest_feed is None
            else SyncPublishedManifests(unit_of_work, manifest_feed, register, lifecycle)
        ),
        process_resyncs=ProcessResyncRequests(unit_of_work, reader),
        publish_heads=PublishHeads(unit_of_work, store_visibility),
        authority=CatalogAuthorityClient(sessions),
        manifest_reader=manifest_reader,
        store_writers=store_writers,
        audit=audit or SafeAuditLogger(),
        metrics=metrics or InMemoryMetrics(),
        settings=coordination,
        resolve_sources=(
            None
            if source_provenance is None
            else ResolveSourceReferences(SqlSourceReferenceStore(sessions), source_provenance)
        ),
    )


__all__ = [
    "CoordinationSettings",
    "MetadataLineageComposition",
    "MetadataLineageStatus",
    "TransactionalUseCase",
    "compose_metadata_lineage",
]
