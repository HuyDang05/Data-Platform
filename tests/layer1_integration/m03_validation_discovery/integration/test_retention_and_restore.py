import hashlib

import pytest

from data_platform.layer1_integration.m03_validation_discovery.infrastructure.artefacts.store import (
    InMemoryArtefactStore,
)


@pytest.mark.integration
def test_immutable_artefact_checksum_survives_round_trip() -> None:
    payload = b"canonical structure"
    checksum = hashlib.sha256(payload).hexdigest()
    store = InMemoryArtefactStore()
    uri = store.put_immutable((payload,), checksum)
    assert b"".join(store.get(uri)) == payload
    assert store.checksum(uri) == checksum
