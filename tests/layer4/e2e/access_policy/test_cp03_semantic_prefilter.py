import pytest
from tests.layer4.access_policy_support import context

from data_platform.layer4.access_policy.adapters.m04_context import to_m04


def test_cp03_current_gap_blocks_before_top_k() -> None:
    with pytest.raises(ValueError, match="L4-FILTER-UNSUPPORTED"):
        to_m04(context())
