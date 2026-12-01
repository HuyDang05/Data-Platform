from data_platform.layer2_processing.m07_chunking_embedding.application.queries.read_lineage import (
    read_lineage,
)


def test_lineage_requires_every_exact_hop() -> None:
    lineage = read_lineage(
        source_ref="s",
        normalization_ref="n",
        extraction_or_raw_ref="e",
        chunk_policy_ref="c",
        tokenizer_ref="t",
        embedding_profile_ref="p",
        run_ref="r",
        checkpoint_ref="k",
    )
    assert lineage.extraction_or_raw_ref == "e"
