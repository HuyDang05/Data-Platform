from uuid import uuid4

from data_platform.layer2_processing.m08_quality_review.public.v1.review import (
    ReviewRunBindingV1,
    ReviewTargetV1,
)


def test_m08_accepts_exact_m07_target() -> None:
    target = ReviewTargetV1(
        organization_id="org",
        owner="L2-M07",
        kind="CHUNK_SET",
        object_id="set",
        version=1,
        checksum="a" * 64,
    )
    binding = ReviewRunBindingV1(
        run_id=uuid4(), step_id=uuid4(), generation=2, input_root="b" * 64, fencing_token=3
    )
    assert target.owner == "L2-M07"
    assert binding.generation == 2
