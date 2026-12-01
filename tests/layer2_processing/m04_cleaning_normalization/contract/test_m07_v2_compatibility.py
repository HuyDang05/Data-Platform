from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.outputs import (
    NormalizedChunkingElementV2,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    ChunkingInputReadRequestV2,
)


def test_m04_exposes_ordered_structure_and_truthful_granularity() -> None:
    fields = NormalizedChunkingElementV2.model_fields
    assert {"ordered_index", "structural_role", "source_granularity", "evidence_ref"} <= set(fields)
    assert ChunkingInputReadRequestV2.model_fields["page_size"].default == 100
