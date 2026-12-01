from data_platform.layer2_processing.m08_quality_review.public.v1 import ReviewOutcomeV1
from data_platform.layer2_processing.m08_quality_review.public.v2 import ReviewOutcomeV2


def test_v1_and_v2_keep_distinct_action_semantics() -> None:
    assert "ACCEPT" in ReviewOutcomeV1.model_json_schema()["properties"]["action"]["enum"]
    assert "APPROVE" in ReviewOutcomeV2.model_json_schema()["properties"]["action"]["enum"]
