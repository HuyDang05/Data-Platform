import pytest
from tests.layer4.access_policy_support import context

from data_platform.layer4.access_policy.adapters.m05_context import to_m05


def test_cp04_current_gap_blocks_before_path() -> None:
    with pytest.raises(ValueError, match="L4-FILTER-UNSUPPORTED"):
        to_m05(context())
