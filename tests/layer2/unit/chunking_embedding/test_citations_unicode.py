from data_platform.layer2.chunking_embedding.domain.citations import CitationKind, CitationSegment
from data_platform.layer2.chunking_embedding.domain.rendering import mask_codepoint_ranges


def test_unicode_codepoint_mask_and_generated_non_evidence() -> None:
    text = "A😀e\u0301Z"
    assert mask_codepoint_ranges(text, ((1, 2),)) == "A[MASK]e\u0301Z"
    generated = CitationSegment(0, 1, CitationKind.GENERATED_LABEL)
    assert generated.source_span_ref is None
