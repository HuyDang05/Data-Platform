import asyncio

from data_platform.layer4_access.m08_access_policy.application.pre_authorize import (
    PreAuthorize,
    PreAuthorizeRequest,
)
from data_platform.layer4_access.m08_access_policy.infrastructure import InMemoryPolicyCatalog
from data_platform.layer4_access.m08_access_policy.public.v1 import VerifiedPrincipalV1
from tests.layer4_access.support.access_policy_support import NOW, FixedClock, grants, snapshot


def test_pre_issues_context_and_conceals_cross_tenant() -> None:
    use_case = PreAuthorize(InMemoryPolicyCatalog((snapshot(),)), FixedClock())
    principal = VerifiedPrincipalV1(
        principal_id="p",
        organization_id="org-a",
        roles=("support",),
        scopes=("orders",),
        authentication_method="TEST",
        verified_at=NOW,
    )
    request = PreAuthorizeRequest(
        "r",
        "a",
        0,
        "org-a",
        "support",
        grants(),
        "CURRENT",
        ("m",),
        NOW.replace(minute=NOW.minute + 1),
    )
    decision, issued, _ = asyncio.run(use_case.execute(principal, request))
    assert decision is not None and issued is not None
    denied = PreAuthorizeRequest(
        "r2",
        "a2",
        0,
        "org-b",
        "support",
        grants(),
        "CURRENT",
        (),
        NOW.replace(minute=NOW.minute + 1),
    )
    assert asyncio.run(use_case.execute(principal, denied))[1] is None
