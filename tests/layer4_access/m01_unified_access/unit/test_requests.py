from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import AccessDenied
from data_platform.layer4_access.m01_unified_access.domain.requests import (
    QueryIntent,
    VerifiedPrincipal,
)


def test_client_organization_cannot_increase_authority() -> None:
    now = datetime.now(UTC)
    intent = QueryIntent(
        "r", "c", "client-org", "SEARCH", "AUTO", ("s",), now + timedelta(seconds=5)
    )
    with pytest.raises(AccessDenied):
        intent.trust(VerifiedPrincipal("p", "trusted-org"), now)
