import hashlib

import pytest

from data_platform.layer2.entity_resolution.composition import build_entity_resolution_runtime
from data_platform.layer2.entity_resolution.infrastructure import (
    LocalBlockingIndex,
    LocalContentStore,
)


def test_tenant_index_content_checksum_and_production_gate() -> None:
    index = LocalBlockingIndex()
    index.add("org-a", "digest", "m2")
    index.add("org-a", "digest", "m1")
    assert index.lookup("org-a", "digest", 10) == ("m1", "m2")
    assert index.lookup("org-b", "digest", 10) == ()
    store = LocalContentStore()
    payload = b"sensitive staged only"
    checksum = hashlib.sha256(payload).hexdigest()
    store.stage("org-a", checksum, payload)
    assert store.read("org-a", checksum) == payload and store.seal("org-a", checksum) == checksum
    with pytest.raises(ValueError):
        build_entity_resolution_runtime(environment="production")
