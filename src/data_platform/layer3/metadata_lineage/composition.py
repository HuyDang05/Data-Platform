"""Capability-gated composition for the L3-M04 catalog authority."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from .application.commands import (
    ClaimJob,
    FinalizeReceipt,
    RecordPage,
    RegisterManifest,
    ResyncManifest,
)
from .application.queries import ReadLineage, ReadStatus, ResolveHead
from .infrastructure.audit import InMemoryMetrics, SafeAuditLogger
from .infrastructure.db.cursors import SignedCursorCodec
from .infrastructure.db.repositories import SqlCatalogRepository
from .infrastructure.db.runtime import CatalogRuntime
from .ports.audit import AuditSink, Authorizer, MetricsSink
from .ports.manifest_reader import ManifestReader
from .ports.store_writers import StoreWriter

MetadataLineageStatus = Literal[
    "NOT_CONFIGURED",
    "NOT_MIGRATED",
    "WAITING_FOR_DEPENDENCY",
    "DEGRADED",
    "AVAILABLE",
]


@dataclass(slots=True)
class MetadataLineageComposition:
    status: MetadataLineageStatus
    session: Session | None = None
    register_manifest: RegisterManifest | None = None
    claim_job: ClaimJob | None = None
    record_page: RecordPage | None = None
    finalize_receipt: FinalizeReceipt | None = None
    resolve_head: ResolveHead | None = None
    read_lineage: ReadLineage | None = None
    read_status: ReadStatus | None = None
    resync_manifest: ResyncManifest | None = None
    manifest_reader: ManifestReader | None = None
    store_writers: tuple[StoreWriter, ...] = ()
    audit: AuditSink | None = None
    metrics: MetricsSink | None = None

    def commit(self) -> None:
        if self.session is None:
            raise RuntimeError("L3_M04_NOT_AVAILABLE")
        self.session.commit()

    def rollback(self) -> None:
        if self.session is not None:
            self.session.rollback()

    def close(self) -> None:
        if self.session is not None:
            self.session.close()


def compose_metadata_lineage(
    runtime: CatalogRuntime,
    *,
    manifest_reader: ManifestReader | None,
    authorizer: Authorizer | None,
    cursor_signing_key: bytes | None = None,
    store_writers: tuple[StoreWriter, ...] = (),
    audit: AuditSink | None = None,
    metrics: MetricsSink | None = None,
) -> MetadataLineageComposition:
    if runtime.capability != "AVAILABLE" or runtime.sessions is None:
        return MetadataLineageComposition(runtime.capability)
    if manifest_reader is None or authorizer is None or cursor_signing_key is None:
        return MetadataLineageComposition("WAITING_FOR_DEPENDENCY")
    session = runtime.sessions()
    repository = SqlCatalogRepository(session, SignedCursorCodec(cursor_signing_key))
    return MetadataLineageComposition(
        "AVAILABLE",
        session,
        RegisterManifest(manifest_reader, repository),
        ClaimJob(repository),
        RecordPage(repository),
        FinalizeReceipt(repository),
        ResolveHead(repository, authorizer),
        ReadLineage(repository, authorizer),
        ReadStatus(repository, authorizer, "AVAILABLE", {}),
        ResyncManifest(repository, authorizer),
        manifest_reader,
        store_writers,
        audit or SafeAuditLogger(),
        metrics or InMemoryMetrics(),
    )


__all__ = ["MetadataLineageComposition", "MetadataLineageStatus", "compose_metadata_lineage"]
