import pytest

from data_platform.layer2.document_extraction.infrastructure.parsers import DocxDocumentParser
from tests.layer2.fixtures.document_extraction.builders import (
    docx_file,
    malformed_docx_with_entity,
)
from tests.layer2.unit.document_extraction.helpers import unit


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
