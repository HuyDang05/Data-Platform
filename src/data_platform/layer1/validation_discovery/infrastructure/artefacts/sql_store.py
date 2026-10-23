"""PostgreSQL-backed immutable candidate artefact storage."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import ImmutableArtefactRow


class SqlImmutableArtefactStore:
    def __init__(
        self, session: Session, organization_id: str, source_id: UUID, config_id: UUID
    ) -> None:
        self._session = session
        self._organization_id = organization_id
        self._source_id = source_id
        self._config_id = config_id

    def put_immutable(self, chunks: Iterable[bytes], checksum: str) -> str:
        value = b"".join(chunks)
        if not value or hashlib.sha256(value).hexdigest() != checksum:
            raise ValueError("artefact checksum mismatch")
        existing = self._session.scalar(
            select(ImmutableArtefactRow).where(
                ImmutableArtefactRow.organization_id == self._organization_id,
                ImmutableArtefactRow.checksum == checksum,
            )
        )
        if existing is not None:
            if existing.serialized_content.encode() != value:
                raise ValueError("immutable artefact checksum collision")
            return f"postgresql://m03-artefacts/{existing.artefact_id}"
        row = ImmutableArtefactRow(
            artefact_id=uuid4(),
            organization_id=self._organization_id,
            source_id=self._source_id,
            config_version_id=self._config_id,
            checksum=checksum,
            byte_length=len(value),
            serialized_content=value.decode(),
            retention_state="ACTIVE",
            created_at=datetime.now(UTC),
        )
        self._session.add(row)
        self._session.flush()
        return f"postgresql://m03-artefacts/{row.artefact_id}"

    def get(self, uri: str) -> Iterable[bytes]:
        row = self._row(uri)
        yield row.serialized_content.encode()

    def checksum(self, uri: str) -> str:
        return self._row(uri).checksum

    def delete_candidate(self, uri: str) -> None:
        row = self._row(uri)
        row.retention_state = "EXPIRED"

    def _row(self, uri: str) -> ImmutableArtefactRow:
        try:
            identifier = UUID(uri.rsplit("/", 1)[1])
        except (ValueError, IndexError) as error:
            raise LookupError("artefact was not found") from error
        row = self._session.scalar(
            select(ImmutableArtefactRow).where(
                ImmutableArtefactRow.artefact_id == identifier,
                ImmutableArtefactRow.organization_id == self._organization_id,
            )
        )
        if row is None or row.retention_state != "ACTIVE":
            raise LookupError("artefact was not found")
        return row
