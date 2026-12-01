from decimal import Decimal

import pytest

from data_platform.layer2_processing.m03_document_extraction.domain import (
    DocxCitation,
    PdfCitation,
    TxtCitation,
)


@pytest.mark.unit
def test_format_locations_enforce_one_based_and_ranges() -> None:
    assert PdfCitation(page=1, block=1, box=(Decimal(0), Decimal(0), Decimal(1), Decimal(1)))
    assert DocxCitation(block=1, paragraph=1)
    assert DocxCitation(block=2, table=1, row=1, column=1)
    assert TxtCitation(byte_start=0, byte_end_exclusive=2, line_start=1, line_end=1)
    with pytest.raises(ValueError):
        PdfCitation(page=0)
    with pytest.raises(ValueError):
        DocxCitation(block=1, paragraph=1, table=1, row=1, column=1)
    with pytest.raises(ValueError):
        TxtCitation(byte_start=2, byte_end_exclusive=2)
