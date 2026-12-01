import pytest

from data_platform.layer2_processing.m08_quality_review.domain.errors import ReworkLimitError
from data_platform.layer2_processing.m08_quality_review.domain.rework import ReworkLineage

pytestmark = pytest.mark.unit


def test_content_changes_share_two_cycle_root_lineage_budget() -> None:
    lineage = ReworkLineage("root")
    assert lineage.consume("EDIT", False).content_cycles == 0
    lineage = lineage.consume("EDIT", True).consume("REWORK", False)
    assert lineage.content_cycles == 2
    with pytest.raises(ReworkLimitError):
        lineage.consume("REWORK", True)
