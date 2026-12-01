from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.completeness import (
    Completeness,
    decide_completeness,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    Availability,
    AvailabilityValue,
)


@pytest.mark.parametrize(
    ("claim", "links"),
    [
        ("PDF_CITATION", ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE", "LOCATOR")),
        ("MONGO_RECORD", ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE")),
        ("SEMANTIC_FACT", ("ARTIFACT", "MEMBERSHIP", "EVIDENCE_ROOT", "ACCEPTED")),
        ("VECTOR_CHUNK", ("ARTIFACT", "MEMBERSHIP", "CITATION_MAP", "SOURCE_REFERENCE")),
    ],
)
def test_ac01_ac04_exact_public_links_are_complete(claim: str, links: tuple[str, ...]) -> None:
    decision = decide_completeness(claim, links)
    assert decision.completeness is Completeness.COMPLETE
    assert decision.m07_instruction == "USE_COMPLETE_SUPPORT"


def test_pdf_and_mongo_absence_is_explicit_and_never_inferred() -> None:
    page = AvailabilityValue(Availability.PRESENT, "12")
    line = AvailabilityValue(Availability.NOT_PROVIDED)
    provider_checksum = AvailabilityValue(Availability.NOT_APPLICABLE)
    assert (page.value, line.value, provider_checksum.value) == ("12", None, None)
    with pytest.raises(ValueError):
        AvailabilityValue(Availability.NOT_PROVIDED, "guessed-line")


def test_confidence_or_relevance_never_replaces_evidence() -> None:
    fact = decide_completeness(
        "SEMANTIC_FACT", ("ARTIFACT", "MEMBERSHIP", "ACCEPTED", "CONFIDENCE")
    )
    vector = decide_completeness("VECTOR_CHUNK", ("ARTIFACT", "MEMBERSHIP", "RELEVANCE"))
    assert fact.missing_link_codes == ("EVIDENCE_ROOT",)
    assert set(vector.missing_link_codes) == {"CITATION_MAP", "SOURCE_REFERENCE"}
