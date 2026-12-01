"""Development/checkpoint-only immutable content-addressed M02 store."""

import hashlib
import io
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    ConflictError,
    IngestionError,
)
from data_platform.layer2_processing.m02_ingestion.ports.raw_content import (
    StagedContent,
)


class LocalRawContentStore:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, organization_id: str, content_key: str) -> Path:
        if not organization_id or not content_key.isalnum():
            raise IngestionError("L2-M02-CONTENT-KEY-INVALID", "NON_RETRYABLE")
        organization_key = hashlib.sha256(organization_id.encode()).hexdigest()
        path = (self._root / organization_key / content_key).resolve()
        if self._root not in path.parents:
            raise IngestionError("L2-M02-CONTENT-KEY-INVALID", "NON_RETRYABLE")
        return path

    def stage(self, organization_id: str, content_key: str, content: bytes) -> StagedContent:
        checksum = hashlib.sha256(content).hexdigest()
        path = self._path(organization_id, content_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
                raise ConflictError("L2-M02-CONTENT-KEY-CONFLICT")
            return StagedContent(content_key, checksum, len(content), datetime.now(UTC))
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            with temporary.open("xb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(path)
        finally:
            if temporary.exists():
                temporary.unlink()
        return StagedContent(content_key, checksum, len(content), datetime.now(UTC))

    def open(self, organization_id: str, content_key: str) -> io.BytesIO:
        path = self._path(organization_id, content_key)
        if not path.is_file():
            raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
        return io.BytesIO(path.read_bytes())

    def delete_orphan(self, organization_id: str, content_key: str) -> bool:
        path = self._path(organization_id, content_key)
        if not path.exists():
            return False
        path.unlink()
        return True


__all__ = ["LocalRawContentStore"]
