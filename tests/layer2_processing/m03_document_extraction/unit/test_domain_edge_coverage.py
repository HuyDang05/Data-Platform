import hashlib
import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import Enum
from pathlib import Path
from uuid import uuid4

import pytest

from data_platform.layer2_processing.m03_document_extraction.application import (
    NotFoundOrUnauthorized,
    ReadExtractionPage,
    require_consumer,
)
from data_platform.layer2_processing.m03_document_extraction.application.commands import (
    seal_document,
)
from data_platform.layer2_processing.m03_document_extraction.domain import (
    CheckpointPosition,
    CompleteDocument,
    DocumentElement,
    DocxCitation,
    ExtractionBinding,
    ExtractionCheckpoint,
    ExtractionObservation,
    ExtractionPolicy,
    ExtractionSession,
    ParserUnitInput,
    ParserUnitReceipt,
    ParserUnitResult,
    PdfCitation,
    RawFileReceipt,
    TxtCitation,
    canonical_json,
    fixed_coordinate,
    signature_format,
)
from data_platform.layer2_processing.m03_document_extraction.domain.errors import (
    BindingMismatch,
    CheckpointMismatch,
    FileChanged,
    ParserTimeout,
    SafetyLimitExceeded,
)
from data_platform.layer2_processing.m03_document_extraction.domain.policy import policy_material
from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers.common import (
    make_element,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionPageV1,
)


def _element(order: int = 1, *, parent: str | None = None) -> DocumentElement:
    return make_element(
        document_version_id="a" * 64,
        raw_file_sha256="b" * 64,
        provider_version="1",
        kind="PARAGRAPH",
        reading_order=order,
        format_ordinal=order,
        text=f"p{order}",
        location=TxtCitation(
            byte_start=order - 1,
            byte_end_exclusive=order,
            line_start=order,
            line_end=order,
            block=order,
            paragraph=order,
        ),
        parent_element_id=parent,
    )


def _checkpoint(
    sequence: int = 1,
    *,
    phase: str = "MATERIALIZING",
    primary: int = 0,
    prior: object = None,
) -> ExtractionCheckpoint:
    kind = {"MATERIALIZING": "RAW_BYTES", "PARSING": "TXT", "TERMINAL": "EOF"}[phase]
    return ExtractionCheckpoint(
        reference_id=uuid4(),
        sequence=sequence,
        source_binding_digest="a" * 64,
        phase=phase,  # type: ignore[arg-type]
        position=CheckpointPosition(kind, primary),  # type: ignore[arg-type]
        prior_reference_id=prior,  # type: ignore[arg-type]
        raw_file_identity_digest=None if phase == "MATERIALIZING" else "b" * 64,
        parser_policy_digest=None if phase == "MATERIALIZING" else "c" * 64,
        unit_batch_id="d" * 64 if phase == "TERMINAL" else None,
    )


@pytest.mark.unit
def test_canonicalization_rejects_ambiguous_values_and_normalizes_supported_values() -> None:
    @dataclass
    class Value:
        at: datetime

    class Choice(Enum):
        ONE = "one"

    assert canonical_json(Value(datetime(2026, 1, 1, tzinfo=UTC)))
    assert canonical_json({"id": uuid4(), "choice": Choice.ONE, "items": (Decimal("1.2"),)})
    with pytest.raises(ValueError):
        canonical_json({"at": datetime(2026, 1, 1)})
    with pytest.raises(ValueError):
        fixed_coordinate(Decimal("NaN"))
    with pytest.raises(ValueError):
        canonical_json({"decimal": Decimal("NaN")})
    with pytest.raises(TypeError):
        canonical_json({1: "not-a-string-key"})
    with pytest.raises(TypeError):
        canonical_json(object())


@pytest.mark.unit
def test_binding_checkpoint_and_session_fail_closed_edges() -> None:
    ids = [uuid4() for _ in range(7)]
    binding = ExtractionBinding(
        "acme", *ids[:5], 1, ids[5], "asset", "drive", "1", "a" * 64, "b" * 64
    )
    with pytest.raises(ValueError):
        replace(binding, organization_id="")
    with pytest.raises(ValueError):
        replace(binding, manifest_version=0)
    with pytest.raises(ValueError):
        replace(binding, parser_policy_digest="BAD")
    with pytest.raises(BindingMismatch):
        binding.assert_same_source(replace(binding, asset_id="other"))
    with pytest.raises(BindingMismatch):
        replace(binding, raw_file_identity_digest="c" * 64).assert_same_extraction(
            replace(binding, raw_file_identity_digest="d" * 64)
        )

    with pytest.raises(ValueError):
        CheckpointPosition("PDF", 0)
    with pytest.raises(ValueError):
        CheckpointPosition("TXT", 0, 0)
    with pytest.raises(ValueError):
        replace(_checkpoint(), sequence=0)
    with pytest.raises(ValueError):
        replace(_checkpoint(), phase="PARSING")
    with pytest.raises(ValueError):
        replace(_checkpoint(), unit_batch_id="d" * 64)

    first = _checkpoint(primary=10)
    candidates = (
        replace(
            _checkpoint(2, primary=11, prior=first.reference_id), source_binding_digest="f" * 64
        ),
        _checkpoint(3, primary=11, prior=first.reference_id),
        _checkpoint(2, primary=11, prior=uuid4()),
        replace(_checkpoint(2, primary=11, prior=first.reference_id), position=first.position),
    )
    for candidate in candidates:
        with pytest.raises(CheckpointMismatch):
            first.assert_successor(candidate)

    parsing = _checkpoint(2, phase="PARSING", primary=1, prior=first.reference_id)
    with pytest.raises(CheckpointMismatch):
        parsing.assert_successor(
            _checkpoint(3, phase="MATERIALIZING", primary=20, prior=parsing.reference_id)
        )
    with pytest.raises(CheckpointMismatch):
        parsing.assert_successor(
            replace(
                _checkpoint(3, phase="PARSING", primary=2, prior=parsing.reference_id),
                raw_file_identity_digest="e" * 64,
            )
        )

    now = datetime(2026, 10, 27, tzinfo=UTC)
    session = ExtractionSession(
        uuid4(), "acme", "x", "ACCEPTED", 1, 1, 1, 2, now + timedelta(minutes=1)
    )
    with pytest.raises(ValueError):
        replace(session, revision=0)
    with pytest.raises(ValueError):
        replace(session, attempt=3)
    with pytest.raises(ValueError):
        replace(session, deadline_at=datetime(2026, 10, 27))
    with pytest.raises(ValueError):
        session.transition("MATERIALIZING", now=now + timedelta(minutes=2), fencing_token=1)
    with pytest.raises(ValueError):
        session.transition("PARSING", now=now, fencing_token=1)
    retry = replace(session, state="RETRYABLE_FAILED", attempt=2)
    with pytest.raises(ValueError):
        retry.transition("MATERIALIZING", now=now, fencing_token=1)


@pytest.mark.unit
def test_citation_document_and_parser_unit_invariant_edges() -> None:
    with pytest.raises(ValueError):
        PdfCitation(page=0)
    with pytest.raises(ValueError):
        PdfCitation(box=(Decimal("2"), Decimal("0"), Decimal("1"), Decimal("1")))
    with pytest.raises(ValueError):
        DocxCitation(block=0, paragraph=1)
    with pytest.raises(ValueError):
        DocxCitation(paragraph=None)
    with pytest.raises(ValueError):
        DocxCitation(paragraph=0)
    with pytest.raises(ValueError):
        TxtCitation(byte_start=1, byte_end_exclusive=1)
    with pytest.raises(ValueError):
        TxtCitation(byte_start=0, byte_end_exclusive=1, line_start=0)
    with pytest.raises(ValueError):
        TxtCitation(byte_start=0, byte_end_exclusive=1, line_start=2, line_end=1)

    element = _element()
    with pytest.raises(ValueError):
        replace(element.citation, locator_id="short")
    with pytest.raises(ValueError):
        replace(element.citation, provider_version="")
    with pytest.raises(ValueError):
        replace(element, reading_order=0)
    with pytest.raises(ValueError):
        replace(element, citation=replace(element.citation, document_version_id="f" * 64))
    with pytest.raises(ValueError):
        replace(element, citation=replace(element.citation, element_id="f" * 64))
    with pytest.raises(ValueError):
        replace(element, text=None)
    with pytest.raises(ValueError):
        replace(element, kind="TABLE", text="duplicate")

    with pytest.raises(ValueError):
        ParserUnitReceipt("u", 0, 1, 1, 1, "c")
    with pytest.raises(ValueError):
        ParserUnitReceipt("u", 1, 2, 1, 1, "c")
    with pytest.raises(ValueError):
        ParserUnitReceipt("u", 1, 1, 3, 2, "c")
    unit = ParserUnitReceipt("u", 1, 1, 1, 1, "c")
    output = hashlib.sha256(canonical_json((element,))).hexdigest()
    base = CompleteDocument("a" * 64, "b" * 64, "c" * 64, (element,), (unit,), output, "d" * 64)
    with pytest.raises(ValueError):
        replace(base, elements=())
    with pytest.raises(ValueError):
        replace(base, elements=(replace(element, document_version_id="f" * 64),))
    second = _element(2)
    with pytest.raises(ValueError):
        replace(base, elements=(element, replace(second, reading_order=1)))
    with pytest.raises(ValueError):
        replace(base, elements=(element, element))
    with pytest.raises(ValueError):
        replace(base, elements=(replace(element, parent_element_id="missing"),))

    valid_input = ParserUnitInput(
        "u", "TXT", "memory://raw", "a" * 64, "b" * 64, "1", 1, 0, 10, 2, 3
    )
    with pytest.raises(ValueError):
        replace(valid_input, format="CSV")
    with pytest.raises(ValueError):
        replace(valid_input, max_bytes=0)
    with pytest.raises(ValueError):
        replace(valid_input, raw_file_reference="path")
    with pytest.raises(ValueError):
        ParserUnitResult("u", (), 1, True, 1)
    with pytest.raises(ValueError):
        ParserUnitResult("u", (element,), 0, True, 1)
    with pytest.raises(ValueError):
        ParserUnitResult("u", (second, element), 2, True, 10)


@pytest.mark.unit
def test_raw_policy_observation_and_error_edges() -> None:
    with pytest.raises(ValueError):
        RawFileReceipt("a" * 64, 0)
    with pytest.raises(ValueError):
        RawFileReceipt("a" * 64, 2, next_offset=1, sealed_sha256="b" * 64)
    raw = RawFileReceipt("a" * 64, 2)
    digest = hashlib.sha256(b"ab").hexdigest()
    for start, content, checksum in ((1, b"a", digest), (0, b"abc", digest), (0, b"ab", "0" * 64)):
        with pytest.raises(ValueError):
            raw.append(start, content, checksum)
    with pytest.raises(ValueError):
        raw.seal(b"ab")
    sealed = raw.append(0, b"ab", digest).seal(b"ab")
    with pytest.raises(ValueError):
        sealed.append(2, b"x", hashlib.sha256(b"x").hexdigest())

    with pytest.raises(ValueError):
        ExtractionPolicy(max_file_bytes=0)
    with pytest.raises(ValueError):
        ExtractionPolicy(max_file_bytes=1, range_bytes=2, max_unit_bytes=1)
    policy = ExtractionPolicy()
    assert policy.checksum and policy_material(policy)
    assert signature_format(b"\xff") is None
    assert signature_format(b"\x00binary") is None
    assert signature_format(b"PK-not-zip") is None

    now = datetime(2026, 10, 27, tzinfo=UTC)
    observation = ExtractionObservation(
        "acme", uuid4(), uuid4(), uuid4(), uuid4(), uuid4(), "start", None, 1, 1, now
    )
    with pytest.raises(ValueError):
        replace(observation, event="")
    with pytest.raises(ValueError):
        replace(observation, occurred_at=datetime(2026, 10, 27))
    with pytest.raises(ValueError):
        replace(observation, file_size_bytes=-1)
    with pytest.raises(ValueError):
        replace(observation, element_count=-1)

    errors = (FileChanged(), SafetyLimitExceeded(), ParserTimeout(), CheckpointMismatch())
    assert [str(error) for error in errors]
    assert errors[2].retryable is True


@pytest.mark.unit
def test_reader_and_seal_failure_edges() -> None:
    with pytest.raises(NotFoundOrUnauthorized):
        require_consumer("L2-M06")

    root = Path("specs/l2-m03-document-extraction/contracts/examples")
    request = DocumentExtractionBatchReadRequestV1.model_validate(
        json.loads((root / "document-extraction-batch-read-request-v1.json").read_text())
    )
    page = DocumentExtractionPageV1.model_validate(
        json.loads((root / "document-extraction-page-v1.json").read_text())
    )

    class Projection:
        def read_sealed_page(
            self, value: DocumentExtractionBatchReadRequestV1
        ) -> DocumentExtractionPageV1:
            return page.model_copy(update={"artifact_checksum": "f" * 64})

    with pytest.raises(ValueError, match="root checksum"):
        ReadExtractionPage(Projection())(request)

    element = _element()
    unit = ParserUnitReceipt("u", 1, 1, 1, 1, "c")
    output = hashlib.sha256(canonical_json((element,))).hexdigest()
    base = CompleteDocument("a" * 64, "b" * 64, "c" * 64, (element,), (unit,), output, "d" * 64)
    with pytest.raises(ValueError, match="output checksum"):
        seal_document(replace(base, output_checksum="e" * 64), uuid4())
    with pytest.raises(ValueError, match="root checksum"):
        seal_document(base, uuid4())
