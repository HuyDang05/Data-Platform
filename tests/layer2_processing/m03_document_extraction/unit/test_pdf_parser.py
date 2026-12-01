from dataclasses import replace

import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers import (
    PdfDocumentParser,
)
from tests.layer2_processing.fixtures.m03_document_extraction.builders import (
    encrypted_pdf,
    pdf_file,
)
from tests.layer2_processing.m03_document_extraction.unit.helpers import unit


@pytest.mark.unit
def test_pdf_page_block_order_and_provenance_are_stable() -> None:
    raw = pdf_file("Stable PDF text")
    parser = PdfDocumentParser(lambda _reference: raw)
    first = parser.parse_unit(unit("PDF"))
    second = parser.parse_unit(unit("PDF"))
    assert first == second
    assert first.elements[0].text == "Stable PDF text"
    assert first.elements[0].citation.location.page == 1  # type: ignore[union-attr]


@pytest.mark.unit
def test_pdf_encryption_corruption_and_page_limit_fail_closed() -> None:
    with pytest.raises(ValueError, match="L2-M03-ENCRYPTED-FILE"):
        PdfDocumentParser(lambda _reference: encrypted_pdf()).parse_unit(unit("PDF"))
    with pytest.raises(ValueError):
        PdfDocumentParser(lambda _reference: b"%PDF-corrupt").parse_unit(unit("PDF"))
    with pytest.raises(ValueError, match="L2-M03-LIMIT-EXCEEDED"):
        PdfDocumentParser(lambda _reference: pdf_file(), max_pages=0).parse_unit(unit("PDF"))
    with pytest.raises(ValueError, match="L2-M03-LIMIT-EXCEEDED"):
        PdfDocumentParser(
            lambda _reference: pdf_file("decoded amplification"),
            max_decoded_page_bytes=1,
        ).parse_unit(unit("PDF"))


@pytest.mark.unit
def test_pdf_without_text_fails_as_ocr_not_available() -> None:
    with pytest.raises(ValueError, match="L2-M03-OCR-NOT-AVAILABLE"):
        PdfDocumentParser(lambda _reference: pdf_file("   ")).parse_unit(unit("PDF"))


@pytest.mark.unit
def test_pdf_resumes_remaining_blocks_on_the_same_page() -> None:
    raw = pdf_file("one\ntwo\nthree")
    parser = PdfDocumentParser(lambda _reference: raw)
    first = parser.parse_unit(replace(unit("PDF"), max_elements=2))
    second = parser.parse_unit(
        replace(
            unit("PDF"),
            start_position=first.next_position,
            start_secondary=first.next_secondary,
            reading_order_start=3,
            max_elements=2,
        )
    )
    assert [item.text.strip() for item in (*first.elements, *second.elements)] == [
        "one",
        "two",
        "three",
    ]
    assert first.next_secondary == 2
    assert second.complete
