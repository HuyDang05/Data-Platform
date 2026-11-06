from collections.abc import Iterable
from hashlib import sha256

import pytest

from data_platform.layer2.publication.infrastructure.encryption import EnvelopeCipher
from data_platform.layer2.publication.infrastructure.storage.object_store import ObjectMetadata
from data_platform.layer2.semantic_enrichment.infrastructure.content.object_store import (
    ObjectSemanticContentStore,
)


class MemoryObjects:
    def __init__(self) -> None:
        self.values: dict[str, bytes] = {}

    def put(self, key: str, body: bytes, metadata: dict[str, str]) -> None:
        self.values[key] = body

    def get(self, key: str) -> bytes:
        return self.values[key]

    def head(self, key: str) -> ObjectMetadata | None:
        body = self.values.get(key)
        return None if body is None else ObjectMetadata(key, len(body), sha256(body).hexdigest())

    def delete(self, key: str) -> None:
        self.values.pop(key, None)

    def list(self, prefix: str, limit: int) -> Iterable[ObjectMetadata]:
        return tuple(
            ObjectMetadata(key, len(self.values[key]), sha256(self.values[key]).hexdigest())
            for key in sorted(self.values)
            if key.startswith(prefix)
        )[:limit]


def test_protected_content_is_encrypted_tenant_bound_and_integrity_checked() -> None:
    objects = MemoryObjects()
    store = ObjectSemanticContentStore(objects, EnvelopeCipher(b"k" * 32, "v1"))
    body = b"restricted semantic text"
    checksum = sha256(body).hexdigest()
    reference = store.stage(
        "tenant-a", body, content_checksum=checksum, encryption_key_ref="key:v1"
    )
    assert body not in objects.values.values()
    assert store.read(reference) == body
    with pytest.raises(PermissionError):
        store.read(type(reference)("tenant-b", reference.content_ref, checksum, "key:v1"))
