import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    DocumentEvidenceLocatorV1,
)


def test_document_evidence_requires_complete_unicode_range() -> None:
    with pytest.raises(ValidationError, match="offsets must be provided together"):
        DocumentEvidenceLocatorV1(source_element_id="e1", codepoint_start=0)
    with pytest.raises(ValidationError, match="greater than"):
        DocumentEvidenceLocatorV1(source_element_id="e1", codepoint_start=4, codepoint_end=4)


def test_document_evidence_accepts_unicode_codepoint_range() -> None:
    locator = DocumentEvidenceLocatorV1(
        source_element_id="e1", codepoint_start=0, codepoint_end=len("đúng")
    )
    assert locator.codepoint_end == 4
