from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.batches import (
    ExactSemanticArtifactRefV1,
)


def test_m06_exposes_human_review_acceptance_basis() -> None:
    schema = ExactSemanticArtifactRefV1.model_json_schema()
    assert "acceptance_basis" in schema["properties"]
    assert "HUMAN_REVIEWED" in str(schema["properties"]["acceptance_basis"])
