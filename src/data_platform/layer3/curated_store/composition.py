"""Compose M01 use cases and adapters behind the exact public ports."""

from collections.abc import Callable

from sqlalchemy.orm import Session

from data_platform.layer3.curated_store.application import (
    ApplyVisibility,
    ReadDocuments,
    ReadEntities,
    ReadFacts,
    ReadRecords,
    WriteCuratedPage,
)
from data_platform.layer3.curated_store.infrastructure.audit import SqlAuditAppender
from data_platform.layer3.curated_store.infrastructure.db.cursors import CursorCodec
from data_platform.layer3.curated_store.infrastructure.db.projections import (
    SqlCuratedProjectionReader,
)
from data_platform.layer3.curated_store.infrastructure.db.repositories import SqlCuratedRepository
from data_platform.layer3.curated_store.ports import ReferenceValidationPort
from data_platform.layer3.curated_store.public.v1 import (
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
            return WriteCuratedPage(
                SqlCuratedRepository(session), self._references, SqlAuditAppender(session)
            ).execute(request)


class _VisibilityAdapter:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def apply(self, command: CuratedVisibilityCommandV1) -> CuratedVisibilityResultV1:
        with self._session_factory() as session:
            return ApplyVisibility(SqlCuratedRepository(session)).execute(command)


class _ReadAdapter:
    def __init__(self, session_factory: Callable[[], Session], cursor_codec: CursorCodec) -> None:
        self._session_factory = session_factory
        self._cursor_codec = cursor_codec

    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        with self._session_factory() as session:
            repository = SqlCuratedProjectionReader(session, self._cursor_codec)
            kind = request.query.query_kind
            reader = (
                ReadEntities(repository)
                if kind in {"GET_ENTITY", "LIST_MEMBERS", "LIST_RELATIONS"}
                else ReadRecords(repository)
                if kind == "LIST_RECORDS"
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
    ) -> None:
        self.write = write
        self.visibility = visibility
        self.read = read


def compose_curated_store(
    *,
    session_factory: Callable[[], Session],
    reference_validation: ReferenceValidationPort,
    cursor_signing_key: bytes,
) -> CuratedStoreComposition:
    codec = CursorCodec(cursor_signing_key)
    return CuratedStoreComposition(
        write=_WriteAdapter(session_factory, reference_validation),
        visibility=_VisibilityAdapter(session_factory),
        read=_ReadAdapter(session_factory, codec),
    )


__all__ = ["CuratedStoreComposition", "compose_curated_store"]
