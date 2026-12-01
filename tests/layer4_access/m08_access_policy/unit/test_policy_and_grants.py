from data_platform.layer4_access.m08_access_policy.domain.grants import GrantSet
from data_platform.layer4_access.m08_access_policy.domain.policies import Policy
from tests.layer4_access.support.access_policy_support import NOW, snapshot


def test_policy_eligibility_and_grant_normalization() -> None:
    item = snapshot()
    policy = Policy(
        item.policy_id,
        item.revision,
        item.checksum,
        item.organization_id,
        item.effective_from,
        item.effective_until,
        item.active,
        item.revoked_at,
        item.purposes,
        GrantSet(scopes=("orders",)),
    )
    assert policy.is_eligible(NOW)
    assert GrantSet(scopes=("orders", "orders")).scopes == ("orders",)
