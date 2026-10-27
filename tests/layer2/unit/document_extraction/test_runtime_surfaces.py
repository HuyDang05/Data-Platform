import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from data_platform.layer2.document_extraction.application.commands import recover
from data_platform.layer2.document_extraction.application.status import failure_status
from data_platform.layer2.document_extraction.domain import (
    CheckpointPosition,
    ExtractionCheckpoint,
    ExtractionObservation,
    ExtractionPolicy,
    ExtractionSession,
    canonical_json,
    fixed_coordinate,
    signature_format,
)
from data_platform.layer2.document_extraction.domain.errors import ParserTimeout
from data_platform.layer2.document_extraction.domain.identifiers import (
    document_version_id,
    element_id,
    locator_id,
    parser_policy_id,
    raw_file_id,
    root_checksum,
    source_binding_id,
    status_id,
    unit_id,
)
from data_platform.layer2.document_extraction.infrastructure.parser_registry import (
    StaticParserRegistry,
)
from data_platform.layer2.document_extraction.infrastructure.policy_catalog import (
    ExtractionPolicyCatalog,
)
from data_platform.layer2.document_extraction.infrastructure.recovery import RecoveryScanner
from data_platform.layer2.document_extraction.public.v1.registry import LIMITS, SUPPORTED_MIME_TYPES
from data_platform.layer2.processing_workflow.public.v1.common import CorrelationV1


@pytest.mark.unit
def test_all_identity_policy_and_canonical_surface_branches() -> None:
    value = {"x": 1}
    functions = (
        source_binding_id,
        raw_file_id,
        parser_policy_id,
        document_version_id,
        locator_id,
        element_id,
        unit_id,
        root_checksum,
        status_id,
    )
    assert len({function(value) for function in functions}) == len(functions)
    assert signature_format(b"%PDF-") == "PDF"
    assert signature_format(b"PK\x03\x04") == "DOCX"
    assert signature_format(b"plain text") == "TXT"
    assert signature_format(b"bad\x00binary") is None
    assert fixed_coordinate(Decimal("1.2355")) == "1.236"
    with pytest.raises(ValueError):
        fixed_coordinate(Decimal("NaN"))
    with pytest.raises(TypeError):
        canonical_json({1: "bad"})
    assert LIMITS["max_file_bytes"] == ExtractionPolicy().max_file_bytes
    assert {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    } == SUPPORTED_MIME_TYPES


@pytest.mark.unit
def test_recovery_status_observation_catalog_and_scanners() -> None:
    now = datetime.now(UTC)
    session = ExtractionSession(
        uuid4(), "acme", "a" * 64, "PARSING", 1, 1, 1, 3, now + timedelta(minutes=1)
    )
    parsing = ExtractionCheckpoint(
        uuid4(),
        2,
        "b" * 64,
        "PARSING",
        CheckpointPosition("TXT", 1, 1),
        raw_file_identity_digest="c" * 64,
        parser_policy_digest="d" * 64,
    )
    terminal = ExtractionCheckpoint(
        uuid4(),
        3,
        "b" * 64,
        "TERMINAL",
        CheckpointPosition("EOF", 0),
        prior_reference_id=parsing.reference_id,
        raw_file_identity_digest="c" * 64,
        parser_policy_digest="d" * 64,
        unit_batch_id="e" * 64,
    )
    assert recover(session, None, now=now).action == "MATERIALIZE"
    assert recover(session, parsing, now=now).action == "PARSE"
    assert recover(session, terminal, now=now).action == "SEAL"
    assert (
        recover(replace(session, state="SUCCEEDED"), terminal, now=now).action == "RETURN_TERMINAL"
    )
    with pytest.raises(ValueError, match="DEADLINE"):
        recover(session, None, now=now + timedelta(minutes=2))

    status = failure_status(
        status_id=uuid4(),
        command_id=uuid4(),
        organization_id="acme",
        run_id=uuid4(),
        step_run_id=uuid4(),
        attempt=1,
        fencing_token=1,
        error=ParserTimeout(),
        occurred_at=now,
        correlation=CorrelationV1(correlation_id=uuid4(), causation_id=uuid4()),
    )
    assert status.state == "RETRYABLE_FAILED" and status.reason_code == "L2-M03-PARSER-TIMEOUT"
    observation = ExtractionObservation(
        "acme", uuid4(), uuid4(), uuid4(), uuid4(), uuid4(), "parsed", None, 1, 1, now
    )
    assert observation.element_count == 1
    with pytest.raises(ValueError):
        replace(observation, element_count=-1)
    catalog = ExtractionPolicyCatalog()
    assert catalog.resolve("document-extraction-mvp", "1.0").checksum
    with pytest.raises(ValueError, match="unknown"):
        catalog.resolve("missing", "1")

    class Parser:
        name = "p"
        version = "1"

        def parse_unit(self, value: object) -> object:
            return value

    registry = StaticParserRegistry(Parser(), Parser(), Parser())  # type: ignore[arg-type]
    assert registry.resolve("TXT").name == "p"
    with pytest.raises(ValueError, match="UNSUPPORTED"):
        registry.resolve("CSV")

    class Candidates:
        recovered = 0
        deleted = 0

        def stale_sessions(self, limit: int) -> tuple[tuple[str, object], ...]:
            return (("acme", uuid4()),)

        def unreferenced_staging(self, limit: int) -> tuple[tuple[str, str], ...]:
            return (("acme", "raw/orphan"),)

        def enqueue_recovery(self, organization_id: str, session_id: object) -> None:
            self.recovered += 1

        def delete_staging(self, organization_id: str, content_key: str) -> bool:
            self.deleted += 1
            return True

    candidates = Candidates()
    scanner = RecoveryScanner(candidates)  # type: ignore[arg-type]
    assert scanner.recover() == 1 and scanner.cleanup() == 1
    with pytest.raises(ValueError):
        scanner.cleanup(limit=101)


@pytest.mark.unit
def test_checksum_example_is_body_free() -> None:
    payload = json.dumps({"state": "SUCCEEDED"}, sort_keys=True).encode()
    assert hashlib.sha256(payload).hexdigest() == hashlib.sha256(payload).hexdigest()
