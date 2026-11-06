from data_platform.layer2.chunking_embedding.domain.overlap import fit_overlap
from data_platform.layer2.chunking_embedding.domain.rendering import prepare_input
from data_platform.layer2.chunking_embedding.infrastructure.tokenizer.fake import FakeTokenizer


def test_exact_prepared_count_and_overlap_precedence() -> None:
    tokenizer = FakeTokenizer()
    prepared = prepare_input("body", prefix="passage: ", context="heading", tokenize=tokenizer)
    assert prepared.token_count == len(tokenizer(prepared.text, add_special_tokens=True))
    assert (
        fit_overlap(
            primary_tokens=690, context_tokens=10, requested_overlap=64, hard_max_tokens=700
        )
        == 0
    )
