import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import BudgetExceeded
from data_platform.layer4_access.m01_unified_access.domain.limits import DEFAULT_LIMITS


@pytest.mark.tc("TC-L4-002")
@pytest.mark.req("FR-13", "NFR-02")
@pytest.mark.parametrize(
    ("field", "value", "accepted"),
    [
        ("body_bytes", 65535, True),
        ("body_bytes", 65536, True),
        ("body_bytes", 65537, False),
        ("query_bytes", 8191, True),
        ("query_bytes", 8192, True),
        ("query_bytes", 8193, False),
        ("scopes", 0, False),
        ("scopes", 1, True),
        ("scopes", 16, True),
        ("scopes", 17, False),
        ("top_k", 0, False),
        ("top_k", 1, True),
        ("top_k", 20, True),
        ("top_k", 21, False),
        ("page_size", 0, False),
        ("page_size", 1, True),
        ("page_size", 100, True),
        ("page_size", 101, False),
    ],
)
def test_request_limits_for_every_bounded_dimension(field: str, value: int, accepted: bool) -> None:
    args = dict(body_bytes=100, query_bytes=100, scopes=1, top_k=1, page_size=1)
    args[field] = value
    if accepted:
        DEFAULT_LIMITS.require_request(**args)
    else:
        with pytest.raises(BudgetExceeded):
            DEFAULT_LIMITS.require_request(**args)


@pytest.mark.tc("TC-L4-002")
@pytest.mark.req("FR-13")
@pytest.mark.parametrize("length", [1048575, 1048576, 1048577])
def test_response_byte_limit(length: int) -> None:
    if length <= DEFAULT_LIMITS.response_bytes:
        DEFAULT_LIMITS.require_response(b"x" * length)
    else:
        with pytest.raises(BudgetExceeded):
            DEFAULT_LIMITS.require_response(b"x" * length)
