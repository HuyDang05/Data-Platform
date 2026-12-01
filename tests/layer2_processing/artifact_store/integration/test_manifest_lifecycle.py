import pytest

from data_platform.layer2_processing.m08_quality_review.domain.artifacts import (
    ArtifactGroup,
    Omission,
)
from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import ManifestHead
from data_platform.layer2_processing.m08_quality_review.domain.partial import validate_partial

pytestmark = pytest.mark.integration


def test_concurrent_correction_head_cas_and_optional_partial_policy() -> None:
    head = ManifestHead("org", "scope", "old", 3)
    assert head.advance("correction", 3).revision == 4
    with pytest.raises(ConflictError):
        head.advance("racer", 2)
    optional = ArtifactGroup("EMBEDDINGS", False, True, ())
    omission = Omission("EMBEDDINGS", "target", "NOT_AVAILABLE", 1, "root")
    assert validate_partial((optional,), (omission,), True) == "PARTIAL"
