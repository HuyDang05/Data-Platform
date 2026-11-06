from data_platform.layer2.chunking_embedding.public.v2 import ApplyChunkReviewRequestV2
from data_platform.layer2.entity_resolution.public.v2.review import ApplyEntityReviewRequestV3
from data_platform.layer2.semantic_enrichment.public.v2 import ApplySemanticReviewRequestV2


def test_each_owner_bridge_is_exactly_scoped() -> None:
    assert ApplyEntityReviewRequestV3.model_fields["owner_module"].default == "L2-M05"
    assert ApplySemanticReviewRequestV2.model_fields["owner_module"].default == "L2-M06"
    assert ApplyChunkReviewRequestV2.model_fields["owner_module"].default == "L2-M07"
