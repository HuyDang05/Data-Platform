"""Checkpoint-only file object store implementing the shared object API."""

import json
from pathlib import Path

from .object_store import ObjectMetadata


class LocalObjectStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, body: bytes, metadata: dict[str, str]) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_bytes() != body:
            raise ValueError("L2-OBJECT-IDEMPOTENCY-CONFLICT")
        path.write_bytes(body)
        path.with_suffix(path.suffix + ".metadata").write_text(
            json.dumps(metadata, sort_keys=True), encoding="utf-8"
        )

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def head(self, key: str) -> ObjectMetadata | None:
        path = self._path(key)
        if not path.is_file():
            return None
        metadata_path = path.with_suffix(path.suffix + ".metadata")
        metadata = (
            json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
        )
        return ObjectMetadata(key, path.stat().st_size, str(metadata.get("sha256", "")))

    def delete(self, key: str) -> None:
        path = self._path(key)
        path.unlink(missing_ok=True)
        path.with_suffix(path.suffix + ".metadata").unlink(missing_ok=True)

    def list(self, prefix: str, limit: int) -> tuple[ObjectMetadata, ...]:
        values = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or path.name.endswith(".metadata"):
                continue
            key = path.relative_to(self.root).as_posix()
            if key.startswith(prefix):
                item = self.head(key)
                if item is not None:
                    values.append(item)
            if len(values) >= limit:
                break
        return tuple(values)

    def _path(self, key: str) -> Path:
        if not key or ".." in key or "\\" in key:
            raise ValueError("L2-OBJECT-KEY-INVALID")
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("L2-OBJECT-KEY-DENIED")
        return path


__all__ = ["LocalObjectStore"]
