import hashlib

import pytest

from data_platform.layer2_processing.m03_document_extraction.domain import (
    CompleteDocument,
    ParserUnitReceipt,
    TxtCitation,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers.common import (
    make_element,
)


def _elements() -> tuple[object, ...]:
    return tuple(
        make_element(
            document_version_id="a" * 64,
            raw_file_sha256="b" * 64,
            provider_version="1",
            kind="PARAGRAPH",
            reading_order=index,
            format_ordinal=index,
            text=f"p{index}",
            location=TxtCitation(
                byte_start=index - 1,
                byte_end_exclusive=index,
                line_start=index,
                line_end=index,
                block=index,
                paragraph=index,
            ),
        )
        for index in (1, 2)
    )


@pytest.mark.unit
def test_complete_document_requires_contiguous_order_and_retains_history() -> None:
    elements = _elements()
    unit = ParserUnitReceipt("c" * 64, 1, 1, 2, 2, "d" * 64)
    output = hashlib.sha256(canonical_json(elements)).hexdigest()
    document = CompleteDocument(
        document_version_id="a" * 64,
        raw_file_sha256="b" * 64,
        parser_policy_digest="e" * 64,
        elements=elements,  # type: ignore[arg-type]
        units=(unit,),
        output_checksum=output,
        root_checksum="f" * 64,
    )
    assert document.completeness == "COMPLETE"
    with pytest.raises(ValueError):
        CompleteDocument(
            document_version_id="a" * 64,
            raw_file_sha256="b" * 64,
            parser_policy_digest="e" * 64,
            elements=(elements[1], elements[0]),  # type: ignore[arg-type]
            units=(unit,),
            output_checksum=output,
            root_checksum="f" * 64,
        )
