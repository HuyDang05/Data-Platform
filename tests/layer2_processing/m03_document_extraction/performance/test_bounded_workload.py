from dataclasses import replace

import pytest

from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionPolicy
from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers import (
    StrictTextParser,
)
from tests.layer2_processing.m03_document_extraction.unit.helpers import unit


@pytest.mark.unit
def test_all_public_work_units_are_bounded() -> None:
    policy = ExtractionPolicy()
    assert policy.range_bytes <= policy.max_file_bytes
    assert policy.max_unit_bytes <= policy.max_file_bytes
    assert policy.parser_timeout_seconds == 30
    parser_unit = replace(unit("TXT"), max_elements=1)
    result = StrictTextParser(lambda _reference: b"one\n\ntwo").parse_unit(parser_unit)
    assert len(result.elements) == 1 and result.complete is False
