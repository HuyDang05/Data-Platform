import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers import (
    DocxDocumentParser,
    PdfDocumentParser,
    StrictTextParser,
)
from tests.layer2_processing.fixtures.m03_document_extraction.builders import (
    docx_file,
    pdf_file,
    text_file,
)
from tests.layer2_processing.m03_document_extraction.unit.helpers import unit


@pytest.mark.e2e
@pytest.mark.parametrize(
    ("format_name", "parser"),
    [
        ("PDF", PdfDocumentParser(lambda _reference: pdf_file())),
        ("DOCX", DocxDocumentParser(lambda _reference: docx_file())),
        ("TXT", StrictTextParser(lambda _reference: text_file("stable"))),
    ],
)
def test_local_pdf_docx_txt_provenance_and_one_hundred_run_stability(
    format_name: str, parser: object
) -> None:
    results = [parser.parse_unit(unit(format_name)) for _ in range(100)]  # type: ignore[attr-defined]
    assert all(result == results[0] for result in results)
    assert all(item.citation.raw_file_sha256 == "b" * 64 for item in results[0].elements)
