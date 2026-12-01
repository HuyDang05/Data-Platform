from pathlib import Path

import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.content import (
    LocalExtractionContentStore,
)


@pytest.mark.e2e
def test_crash_before_seal_has_zero_public_partial_effect(tmp_path: Path) -> None:
    store = LocalExtractionContentStore(tmp_path)
    store.stage("acme", "RAW", "raw/crash")
    store.append("acme", "raw/crash", b"partial")
    with pytest.raises(ValueError, match="NOT-FOUND"):
        store.open("acme", "raw/crash")
    assert store.delete_orphan("acme", "raw/crash")
