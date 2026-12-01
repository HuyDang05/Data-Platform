import math

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.domain.vectors import (
    canonicalize_vector,
)


@pytest.mark.parametrize("values", [(math.nan, 1.0), (math.inf, 1.0), (0.0, 0.0)])
def test_invalid_vectors_are_rejected(values: tuple[float, float]) -> None:
    with pytest.raises(ValueError):
        canonicalize_vector(values, 2)


def test_float32_checksum_is_stable() -> None:
    assert (
        canonicalize_vector((3.0, 4.0), 2).checksum == canonicalize_vector((3.0, 4.0), 2).checksum
    )
