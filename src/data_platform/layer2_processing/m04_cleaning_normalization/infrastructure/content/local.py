"""Checksum-addressed local content store for development/checkpoint only."""

import hashlib
import io
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Literal
from uuid import uuid4


class LocalNormalizationContentStore:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, organization_id: str, key: str, *, staged: bool) -> Path:
        if not organization_id or any(value in organization_id for value in ("/", "\\", "..")):
            raise ValueError("invalid organization key")
        folder = "staging" if staged else "sealed"
        path = (self._root / organization_id / folder / key).resolve()
        if self._root not in path.parents:
            raise ValueError("content path escapes root")
        return path

    def stage(self, organization_id: str, payload: bytes) -> tuple[str, str, int]:
        checksum = hashlib.sha256(payload).hexdigest()
        key = f"{uuid4().hex}.stage"
        path = self._path(organization_id, key, staged=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return key, checksum, len(payload)

    def seal(self, organization_id: str, staging_key: str, checksum: str) -> str:
        staged = self._path(organization_id, staging_key, staged=True)
        payload = staged.read_bytes()
        if hashlib.sha256(payload).hexdigest() != checksum:
            raise ValueError("L2-M04-CONTENT-CHECKSUM-MISMATCH")
        key = checksum
        sealed = self._path(organization_id, key, staged=False)
        sealed.parent.mkdir(parents=True, exist_ok=True)
        if not sealed.exists():
            sealed.write_bytes(payload)
        staged.unlink(missing_ok=True)
        return key

    @contextmanager
    def open(self, organization_id: str, content_key: str) -> Iterator[BinaryIO]:
        payload = self._path(organization_id, content_key, staged=False).read_bytes()
        with io.BytesIO(payload) as stream:
            yield stream

    def discard(self, organization_id: str, staging_key: str) -> None:
        self._path(organization_id, staging_key, staged=True).unlink(missing_ok=True)


def build_local_content_store(
    profile: Literal["development", "checkpoint", "production", "production_like"],
    root: Path,
) -> LocalNormalizationContentStore:
    if profile in {"production", "production_like"}:
        raise ValueError("local normalization content store is forbidden in production")
    return LocalNormalizationContentStore(root)


__all__ = ["LocalNormalizationContentStore", "build_local_content_store"]
