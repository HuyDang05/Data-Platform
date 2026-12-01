from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer4_access.m01_unified_access.application.mapping import map_error
from data_platform.layer4_access.m01_unified_access.domain.errors import AccessDenied


def test_error_mapping_is_stable_and_conceals_exception_text() -> None:
    value = map_error(
        AccessDenied("secret topology"), correlation_id=UUID(int=1), now=datetime.now(UTC)
    )
    assert value.code == "L4_ACCESS_DENIED"
    assert "secret" not in value.message
