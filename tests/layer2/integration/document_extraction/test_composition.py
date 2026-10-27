from pathlib import Path

import pytest

from data_platform.layer2.document_extraction.composition import DocumentExtractionGate
from data_platform.layer2.document_extraction.infrastructure.content import (
    build_local_content_store,
)
from data_platform.layer2.document_extraction.workers import document_extraction_registration


@pytest.mark.integration
def test_local_production_and_closed_global_activation_gates(tmp_path: Path) -> None:
    assert build_local_content_store("development", tmp_path)
    with pytest.raises(RuntimeError, match="forbidden"):
        build_local_content_store("production", tmp_path)
    gate = DocumentExtractionGate(True, True, True, False, "checkpoint")
    assert gate.checkpoint_approved is False
    assert not document_extraction_registration(
        contract_bridge_passed=True,
        file_reader_v2_enabled=True,
        runtime_enabled=True,
        checkpoint_approved=False,
    ).enabled
