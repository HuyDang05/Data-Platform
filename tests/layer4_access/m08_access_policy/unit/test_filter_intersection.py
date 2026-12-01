from data_platform.layer4_access.m08_access_policy.domain.filters import intersect_grants
from data_platform.layer4_access.m08_access_policy.domain.grants import GrantSet


def test_intersection_never_widens() -> None:
    result = intersect_grants(
        GrantSet(scopes=("a", "forged"), asset_ids=("x", "forged")),
        GrantSet(scopes=("a",), asset_ids=("x",)),
    )
    assert result.scopes == ("a",)
    assert result.asset_ids == ("x",)
