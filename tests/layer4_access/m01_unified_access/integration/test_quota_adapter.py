import asyncio

from data_platform.layer4_access.m01_unified_access.domain.requests import VerifiedPrincipal
from data_platform.layer4_access.m01_unified_access.infrastructure.quota import ExternalQuotaAdapter
from data_platform.layer4_access.m01_unified_access.ports import QuotaReservation


def test_quota_uses_principal_and_organization_atomically() -> None:
    seen: list[tuple[str, str]] = []

    async def reserve(principal: str, organization: str) -> QuotaReservation:
        seen.append((principal, organization))
        return QuotaReservation("r", True)

    value = asyncio.run(ExternalQuotaAdapter(reserve).reserve(VerifiedPrincipal("p", "org")))
    assert value.accepted is True
    assert seen == [("p", "org")]
