from pathlib import Path

import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.content import (
    build_local_content_store,
)


def test_local_content_is_checksum_verified_and_forbidden_in_production(tmp_path: Path) -> None:
    store = build_local_content_store("checkpoint", tmp_path)
    key, digest, size = store.stage("org", b"normalized")
    assert size == 10
    sealed = store.seal("org", key, digest)
    with store.open("org", sealed) as stream:
        assert stream.read() == b"normalized"
    with pytest.raises(ValueError, match="forbidden"):
        build_local_content_store("production", tmp_path)
