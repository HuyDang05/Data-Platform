import asyncio

from data_platform.layer4_access.m08_access_policy.application.revalidate_authority import (
    RevalidateAuthority,
)
from data_platform.layer4_access.m08_access_policy.domain.revalidation import revalidation_outcome
from data_platform.layer4_access.m08_access_policy.infrastructure import InMemoryPolicyCatalog
from tests.layer4_access.support.access_policy_support import FixedClock, context, snapshot


def test_revalidation_allows_one_whole_retry_only() -> None:
    assert (
        revalidation_outcome(
            policy_state="CHANGED", pin_states=(), attempt_number=0, expired=False
        )[0]
        == "RETRY_WHOLE_REQUEST"
    )
    assert (
        revalidation_outcome(
            policy_state="CHANGED", pin_states=(), attempt_number=1, expired=False
        )[0]
        == "DENY"
    )


def test_application_releases_only_still_eligible_authority() -> None:
    class Snapshots:
        async def observe_pins(
            self, organization_id: str, manifest_ids: tuple[str, ...]
        ) -> dict[str, str]:
            assert organization_id == "org-a"
            return {item: "STILL_ELIGIBLE" for item in manifest_ids}

    use_case = RevalidateAuthority(InMemoryPolicyCatalog((snapshot(),)), Snapshots(), FixedClock())
    assert asyncio.run(use_case.execute(context())).outcome == "RELEASE"
    assert (
        revalidation_outcome(
            policy_state="REVOKED", pin_states=(), attempt_number=0, expired=False
        )[0]
        == "DENY"
    )
