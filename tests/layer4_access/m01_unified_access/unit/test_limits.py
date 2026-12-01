import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import BudgetExceeded
from data_platform.layer4_access.m01_unified_access.domain.limits import DEFAULT_LIMITS


def test_limits_accept_exact_boundaries_and_reject_overflow() -> None:
    DEFAULT_LIMITS.require_request(
        body_bytes=65536, query_bytes=8192, scopes=16, top_k=20, page_size=100
    )
    with pytest.raises(BudgetExceeded):
        DEFAULT_LIMITS.require_request(
            body_bytes=65537, query_bytes=1, scopes=1, top_k=1, page_size=1
        )
