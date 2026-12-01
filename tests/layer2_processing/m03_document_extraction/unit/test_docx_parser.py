from dataclasses import replace

import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers import (
    DocxDocumentParser,
)
from tests.layer2_processing.fixtures.m03_document_extraction.builders import (
    docx_file,
    malformed_docx_with_entity,
)
from tests.layer2_processing.m03_document_extraction.unit.helpers import unit


@pytest.mark.unit
def test_docx_heading_paragraph_table_and_cells_follow_body_order() -> None:
    result = DocxDocumentParser(lambda _reference: docx_file()).parse_unit(unit("DOCX"))
    assert [item.kind for item in result.elements] == [
        "HEADING",
        "PARAGRAPH",
        "TABLE",
        "CELL",
        "CELL",
    ]
    assert result.elements[-2].text == "A"
    assert result.elements[-1].text == "B"


@pytest.mark.unit
def test_docx_entity_and_zip_ratio_are_rejected() -> None:
    with pytest.raises(ValueError, match="L2-M03-MALFORMED-XML"):
        DocxDocumentParser(lambda _reference: malformed_docx_with_entity()).parse_unit(unit("DOCX"))
    with pytest.raises(ValueError, match="L2-M03-ZIP-BOMB"):
        DocxDocumentParser(lambda _reference: docx_file(), max_ratio=1).parse_unit(unit("DOCX"))


@pytest.mark.unit
def test_docx_resumes_remaining_cells_inside_the_same_table() -> None:
    raw = docx_file()
    parser = DocxDocumentParser(lambda _reference: raw)
    first = parser.parse_unit(replace(unit("DOCX"), max_elements=4))
    second = parser.parse_unit(
        replace(
            unit("DOCX"),
            start_position=first.next_position,
            start_secondary=first.next_secondary,
            reading_order_start=5,
            max_elements=4,
        )
    )
    combined = (*first.elements, *second.elements)
    assert [item.kind for item in combined] == [
        "HEADING",
        "PARAGRAPH",
        "TABLE",
        "CELL",
        "CELL",
    ]
    assert [item.text for item in combined if item.kind == "CELL"] == ["A", "B"]
    assert combined[-1].parent_element_id == combined[2].element_id
    assert second.complete
