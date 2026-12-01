from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from data_platform.layer2_processing.m03_document_extraction.domain import (
    CheckpointPosition,
    ExtractionCheckpoint,
    ExtractionPolicy,
    ExtractionSession,
    route,
)
from data_platform.layer2_processing.m03_document_extraction.domain.errors import UnsupportedFile


@pytest.mark.unit
def test_policy_route_checkpoint_and_fenced_session() -> None:
    policy = ExtractionPolicy()
    assert policy.max_file_bytes == 100 * 1024 * 1024
    assert route("application/pdf", b"%PDF-1.7") == "PDF"
    with pytest.raises(UnsupportedFile):
        route("text/plain", b"%PDF-1.7")
    first = ExtractionCheckpoint(
        reference_id=uuid4(),
        sequence=1,
        source_binding_digest="a" * 64,
        phase="MATERIALIZING",
        position=CheckpointPosition("RAW_BYTES", 10),
    )
    second = ExtractionCheckpoint(
        reference_id=uuid4(),
        sequence=2,
        prior_reference_id=first.reference_id,
        source_binding_digest="a" * 64,
        phase="MATERIALIZING",
        position=CheckpointPosition("RAW_BYTES", 20),
    )
    first.assert_successor(second)
    now = datetime.now(UTC)
    session = ExtractionSession(
        uuid4(), "acme", "b" * 64, "ACCEPTED", 1, 1, 1, 3, now + timedelta(minutes=1)
    )
    assert session.transition("MATERIALIZING", now=now, fencing_token=1).revision == 2
    with pytest.raises(ValueError):
        session.transition("PARSING", now=now, fencing_token=2)
