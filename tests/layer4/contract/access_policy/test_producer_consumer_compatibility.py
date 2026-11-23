import pytest
from tests.layer4.access_policy_support import context

from data_platform.layer4.access_policy.adapters.m02_context import to_m02
from data_platform.layer4.access_policy.adapters.m04_context import to_m04


def test_lossless_supported_mapping_and_fail_closed_gap() -> None:
    assert to_m02(context()).obligation_codes == ("mask-phone",)
    with pytest.raises(ValueError, match="UNSUPPORTED"):
        to_m04(context())
