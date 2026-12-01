from data_platform.layer2_processing.m07_chunking_embedding.domain.chunks import is_low_value


def test_short_important_content_is_retained() -> None:
    assert is_low_value("!", token_count=1) == "PUNCTUATION_ONLY"
    assert is_low_value("!", token_count=1, important=True) is None
