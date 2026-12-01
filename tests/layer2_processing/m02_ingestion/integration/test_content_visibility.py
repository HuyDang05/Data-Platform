from pathlib import Path

import pytest

from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    ConflictError,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.content import (
    LocalRawContentStore,
)


@pytest.mark.integration
def test_content_stage_is_immutable_and_checksum_verified(tmp_path: Path) -> None:
    store = LocalRawContentStore(tmp_path)
    first = store.stage("org", "a" * 64, b"body")
    second = store.stage("org", "a" * 64, b"body")
    assert first.checksum == second.checksum
    with pytest.raises(ConflictError):
        store.stage("org", "a" * 64, b"changed")
    with store.open("org", "a" * 64) as stream:
        assert stream.read() == b"body"
