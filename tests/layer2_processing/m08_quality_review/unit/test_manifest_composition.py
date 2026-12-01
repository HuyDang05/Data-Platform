import pytest

from data_platform.layer2_processing.m08_quality_review.domain.artifacts import (
    ArtifactEntry,
    ArtifactGroup,
    Omission,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2_processing.m08_quality_review.domain.partial import validate_partial

pytestmark = pytest.mark.unit


def _entry(logical: str = "a") -> ArtifactEntry:
    return ArtifactEntry(logical, f"artifact-{logical}", 1, "RAW", logical * 64, 2, "L2-M04", True)


def test_manifest_checksum_is_deterministic_across_group_entry_order() -> None:
    group_a = ArtifactGroup("RAW", True, True, (_entry("a"), _entry("b")))
    group_b = ArtifactGroup("RAW", True, True, (_entry("b"), _entry("a")))
    args = ("m", "logical", 1, "org", "run", 1, "scope")
    first = ArtifactManifest(*args, (group_a,), (), "report", "lineage", "COMPLETE")
    second = ArtifactManifest(*args, (group_b,), (), "report", "lineage", "COMPLETE")
    assert first.content_checksum == second.content_checksum


def test_partial_requires_optional_declared_omission_and_required_closure() -> None:
    optional = ArtifactGroup("EMBEDDINGS", False, True, ())
    omission = Omission("EMBEDDINGS", "target", "UNAVAILABLE", 1, "root")
    assert validate_partial((optional,), (omission,), True) == "PARTIAL"
    with pytest.raises(ValueError):
        validate_partial((ArtifactGroup("RAW", True, True, ()),), (), True)
