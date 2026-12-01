"""Development-only atomic content store for raw, unit and sealed-root objects."""

from __future__ import annotations

import hashlib
import io
import os
from datetime import UTC, datetime
from pathlib import Path

from data_platform.layer2_processing.m03_document_extraction.ports import ContentReceipt


class LocalExtractionContentStore:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, organization_id: str, content_key: str, *, staged: bool = False) -> Path:
        if not organization_id or not content_key or ".." in content_key or "\\" in content_key:
            raise ValueError("L2-M03-CONTENT-KEY-INVALID")
        organization_key = hashlib.sha256(organization_id.encode()).hexdigest()
        suffix = ".part" if staged else ".sealed"
        path = (self._root / organization_key / f"{content_key}{suffix}").resolve()
        if self._root not in path.parents:
            raise ValueError("L2-M03-CONTENT-KEY-INVALID")
        return path

    @staticmethod
    def _receipt(
        organization_id: str, kind: str, content_key: str, path: Path, *, sealed: bool
    ) -> ContentReceipt:
        body = path.read_bytes() if path.exists() else b""
        return ContentReceipt(
            organization_id=organization_id,
            kind=kind,  # type: ignore[arg-type]
            content_key=content_key,
            checksum_sha256=hashlib.sha256(body).hexdigest(),
            size_bytes=len(body),
            sealed=sealed,
            recorded_at=datetime.now(UTC),
        )

    def stage(self, organization_id: str, kind: str, content_key: str) -> ContentReceipt:
        if kind not in {"RAW", "UNIT", "ROOT"}:
            raise ValueError("L2-M03-CONTENT-KIND-INVALID")
        sealed = self._path(organization_id, content_key)
        if sealed.exists():
            return self._receipt(organization_id, kind, content_key, sealed, sealed=True)
        path = self._path(organization_id, content_key, staged=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)
        return self._receipt(organization_id, kind, content_key, path, sealed=False)

    def append(self, organization_id: str, content_key: str, content: bytes) -> ContentReceipt:
        if not content:
            raise ValueError("L2-M03-CONTENT-EMPTY-APPEND")
        path = self._path(organization_id, content_key, staged=True)
        if not path.exists() or self._path(organization_id, content_key).exists():
            raise ValueError("L2-M03-CONTENT-NOT-STAGED")
        with path.open("ab") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        kind = content_key.split("/", 1)[0].upper()
        return self._receipt(organization_id, kind, content_key, path, sealed=False)

    def seal(self, organization_id: str, content_key: str) -> ContentReceipt:
        staged = self._path(organization_id, content_key, staged=True)
        sealed = self._path(organization_id, content_key)
        if sealed.exists():
            kind = content_key.split("/", 1)[0].upper()
            return self._receipt(organization_id, kind, content_key, sealed, sealed=True)
        if not staged.exists() or staged.stat().st_size < 1:
            raise ValueError("L2-M03-CONTENT-NOT-STAGED")
        staged.replace(sealed)
        kind = content_key.split("/", 1)[0].upper()
        return self._receipt(organization_id, kind, content_key, sealed, sealed=True)

    def open(self, organization_id: str, content_key: str) -> io.BytesIO:
        path = self._path(organization_id, content_key)
        if not path.is_file():
            raise ValueError("L2-M03-NOT-FOUND")
        return io.BytesIO(path.read_bytes())

    def read_range(self, organization_id: str, content_key: str, start: int, end: int) -> bytes:
        if start < 0 or end <= start:
            raise ValueError("L2-M03-RANGE-INVALID")
        with self.open(organization_id, content_key) as stream:
            stream.seek(start)
            return stream.read(end - start)

    def delete_orphan(self, organization_id: str, content_key: str) -> bool:
        path = self._path(organization_id, content_key, staged=True)
        if not path.exists():
            return False
        path.unlink()
        return True

    def read_raw_reference(self, reference: str) -> bytes:
        """Resolve a checksum-only parser reference without exposing a host path."""
        prefix = "m03-raw://"
        checksum = reference.removeprefix(prefix)
        if not reference.startswith(prefix) or len(checksum) != 64:
            raise ValueError("L2-M03-RAW-REFERENCE-INVALID")
        for path in self._root.glob("*/raw/*.sealed"):
            payload = path.read_bytes()
            if hashlib.sha256(payload).hexdigest() == checksum:
                return payload
        raise ValueError("L2-M03-NOT-FOUND")


__all__ = ["LocalExtractionContentStore"]
