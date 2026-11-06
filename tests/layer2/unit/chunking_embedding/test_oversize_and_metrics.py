from data_platform.layer2.chunking_embedding.domain.metrics import ratio_bp
from data_platform.layer2.chunking_embedding.domain.splitting import split_text


def test_indivisible_oversize_is_not_truncated_and_empty_metrics_are_defined() -> None:
    text = "abcdef"
    part = split_text(text, max_tokens=2, token_offsets=((0, 1), (1, 2), (2, 3)), indivisible=True)[
        0
    ]
    assert part.text == text and part.indivisible_oversize
    assert ratio_bp(0, 0, empty_value=10000) == 10000
