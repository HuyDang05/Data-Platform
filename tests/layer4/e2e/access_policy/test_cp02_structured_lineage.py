from tests.layer4.access_policy_support import context

from data_platform.layer4.access_policy.adapters.m03_context import to_m03
from data_platform.layer4.access_policy.adapters.m06_context import to_m06


def test_cp02_contract_lane_preserves_history_and_filters() -> None:
    item = context(snapshot_mode="PINNED", historical_access=True)
    assert "SOURCE" in to_m03(item).mandatory_filter_dimensions
    assert to_m06(item).filters.allowed_field_ids == item.field_ids
