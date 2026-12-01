"""Compose M01 use cases and adapters behind the exact public ports."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application import (
    ApplyVisibility,
    ReadDocuments,
    ReadEntities,
    ReadFacts,
    ReadRecords,
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import SqlAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.bulk import (
    BundleWrite,
    SqlCuratedBundleWriter,
    page_key,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.cursors import CursorCodec
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.projections import (
    SqlCuratedProjectionReader,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationPort
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
    CuratedVisibilityCommandV1,
    CuratedVisibilityResultV1,
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)


class _WriteAdapter:
    def __init__(
        self, session_factory: Callable[[], Session], references: ReferenceValidationPort
    ) -> None:
        self._session_factory = session_factory
        self._references = references

    def write(self, request: CuratedWriteRequestV1) -> CuratedWriteResultV1:
        with self._session_factory() as session:
            result = WriteCuratedPage(
                SqlCuratedRepository(session), self._references, SqlAuditAppender(session)
            ).execute(request)
            if result.status == "FAILED":
                # Never keep a partially applied page: a failure rolls everything back.
                session.rollback()
            else:
                # COMMITTED already committed page + audit together; an UNCHANGED replay only
                # appended its audit row, which is persisted here.
                session.commit()
            return result


@dataclass(slots=True)  # a plain record (protocol members are settable)
class _CarryRoute:
    organization_id: str
    route_id: str
    correlation_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    group_kind: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    reference_receipt_id: str


class _CarryAdapter:
    """Carry an unchanged artifact of an activated manifest into a new manifest (or None)."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def __call__(self, route: Any) -> tuple[tuple[int, str], ...] | None:
        carry = _CarryRoute(
            route.organization_id,
            route.route_id,
            route.correlation_id,
            route.scope_key,
            route.manifest_id,
            route.manifest_version,
            route.manifest_checksum,
            route.group_kind,
            route.artifact_id,
            route.artifact_version,
            route.artifact_checksum,
            route.reference_validation_receipt.receipt_id,
        )
        with self._session_factory() as session:
            return SqlCuratedRepository(session).carry_forward(carry)


class _BundleAdapter:
    """Set-based writes and carry-forward for M04 route bundles (one transaction each)."""

    def __init__(
        self, session_factory: Callable[[], Session], references: ReferenceValidationPort
    ) -> None:
        self._session_factory = session_factory
        self._references = references

    def write_many(self, requests: Sequence[CuratedWriteRequestV1]) -> list[BundleWrite]:
        """One outcome per request, in request order."""
        with self._session_factory() as session:
            try:
                found = SqlCuratedBundleWriter(session).write_pages(requests, self._references)
                return [found[page_key(request)] for request in requests]
            except BaseException:
                session.rollback()
                raise

    def carry_many(self, routes: Sequence[Any]) -> dict[str, tuple[tuple[int, str], ...]]:
        carry = [
            _CarryRoute(
                route.organization_id,
                route.route_id,
                route.correlation_id,
                route.scope_key,
                route.manifest_id,
                route.manifest_version,
                route.manifest_checksum,
                route.group_kind,
                route.artifact_id,
                route.artifact_version,
                route.artifact_checksum,
                route.reference_validation_receipt.receipt_id,
            )
            for route in routes
        ]
        with self._session_factory() as session:
            try:
                return SqlCuratedBundleWriter(session).carry_forward(carry)
            except BaseException:
                session.rollback()
                raise


class _VisibilityAdapter:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def apply(self, command: CuratedVisibilityCommandV1) -> CuratedVisibilityResultV1:
        with self._session_factory() as session:
            return ApplyVisibility(SqlCuratedRepository(session)).execute(command)


class _ReadAdapter:
    def __init__(
        self,
        session_factory: Callable[[], Session],
        cursor_codec: CursorCodec,
        *,
        statement_timeout_seconds: float | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._cursor_codec = cursor_codec
        self._timeout_ms = (
            None if statement_timeout_seconds is None else int(statement_timeout_seconds * 1000)
        )

    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        with self._session_factory() as session:
            if self._timeout_ms is not None and session.get_bind().dialect.name == "postgresql":
                # Transaction-scoped (is_local=true): valid behind the Supavisor transaction
                # pooler and never leaks to the next transaction on the shared backend. A read
                # that outlives its caller's deadline is cancelled by the server instead of
                # holding a pooled connection; the error propagates as a dependency failure.
                session.execute(
                    text("SELECT set_config('statement_timeout', :timeout, true)"),
                    {"timeout": f"{self._timeout_ms}ms"},
                )
            repository = SqlCuratedProjectionReader(session, self._cursor_codec)
            kind = request.query.query_kind
            reader = (
                ReadEntities(repository)
                if kind in {"GET_ENTITY", "LIST_MEMBERS", "LIST_RELATIONS", "LOOKUP_ENTITY"}
                else ReadRecords(repository)
                if kind in {"LIST_RECORDS", "LIST_ENTITY_RECORDS"}
                else ReadFacts(repository)
                if kind == "LIST_FACTS"
                else ReadDocuments(repository)
            )
            return reader.execute(request)


class CuratedStoreComposition:
    def __init__(
        self,
        *,
        write: _WriteAdapter,
        visibility: _VisibilityAdapter,
        read: _ReadAdapter,
        carry: _CarryAdapter | None = None,
        bundle: _BundleAdapter | None = None,
    ) -> None:
        self.write = write
        self.visibility = visibility
        self.read = read
        self.carry = carry
        self.bundle = bundle


def compose_curated_store(
    *,
    session_factory: Callable[[], Session],
    reference_validation: ReferenceValidationPort,
    cursor_signing_key: bytes,
    read_statement_timeout_seconds: float | None = None,
) -> CuratedStoreComposition:
    """``read_statement_timeout_seconds`` bounds every public read on PostgreSQL; writes,
    visibility and route materialization keep the server default."""
    codec = CursorCodec(cursor_signing_key)
    return CuratedStoreComposition(
        write=_WriteAdapter(session_factory, reference_validation),
        visibility=_VisibilityAdapter(session_factory),
        read=_ReadAdapter(
            session_factory, codec, statement_timeout_seconds=read_statement_timeout_seconds
        ),
        carry=_CarryAdapter(session_factory),
        bundle=_BundleAdapter(session_factory, reference_validation),
    )


__all__ = ["CuratedStoreComposition", "compose_curated_store"]
