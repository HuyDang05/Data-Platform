"""Write-once streaming artefact store with checksum verification."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable


class InMemoryArtefactStore:
    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}

    def put_immutable(self, chunks: Iterable[bytes], checksum: str) -> str:
        value = b"".join(chunks)
        actual = hashlib.sha256(value).hexdigest()
        if actual != checksum:
            raise ValueError("artefact checksum mismatch")
        uri = f"artifact://sha256/{checksum}"
        existing = self._objects.get(uri)
        if existing is not None and existing != value:
            raise ValueError("immutable artefact already exists with different content")
        self._objects[uri] = value
        return uri

    def get(self, uri: str) -> Iterable[bytes]:
        yield self._objects[uri]

    def checksum(self, uri: str) -> str:
        return hashlib.sha256(self._objects[uri]).hexdigest()

    def delete_candidate(self, uri: str) -> None:
        self._objects.pop(uri, None)
