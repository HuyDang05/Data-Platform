from pathlib import Path

import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.content import (
    LocalExtractionContentStore,
)


@pytest.mark.integration
def test_stage_append_seal_visibility_checksum_and_orphan_cleanup(tmp_path: Path) -> None:
    store = LocalExtractionContentStore(tmp_path)
    store.stage("acme", "RAW", "raw/key")
    store.append("acme", "raw/key", b"abc")
    with pytest.raises(ValueError, match="NOT-FOUND"):
        store.open("acme", "raw/key")
    receipt = store.seal("acme", "raw/key")
    assert receipt.sealed and store.open("acme", "raw/key").read() == b"abc"
    assert store.read_range("acme", "raw/key", 1, 3) == b"bc"
    store.stage("acme", "UNIT", "unit/orphan")
    assert store.delete_orphan("acme", "unit/orphan") is True
