"""Six provider policies permit metadata operations and prohibit execution/payload."""

import pytest

from data_platform.layer1.connector_adapters.domain.provider_policies import (
    google_drive,
    mcp,
    mongodb,
    postgresql,
    rest_openapi,
    s3_compatible,
)


@pytest.mark.parametrize(
    ("policy", "allowed", "raw"),
    [
        (postgresql, "DISCOVER_CATALOG", {"name": "customers"}),
        (mongodb, "LIST_COLLECTIONS", {"database": "crm", "name": "customers"}),
        (s3_compatible, "HEAD_OBJECT", {"bucket": "raw", "key": "a.csv"}),
        (google_drive, "GET_FILE_METADATA", {"file_id": "1", "name": "a.csv"}),
        (rest_openapi, "LIST_OPERATIONS", {"http_method": "get", "path_template": "/v1/a"}),
        (mcp, "LIST_TOOL_DESCRIPTORS", {"kind": "MCP_TOOL", "name": "lookup"}),
    ],
)
def test_provider_policy_matrix(policy: object, allowed: str, raw: dict[str, object]) -> None:
    assert policy.permits(allowed) is True  # type: ignore[attr-defined]
    assert policy.permits("FETCH_PAYLOAD") is False  # type: ignore[attr-defined]
    assert policy.normalize(raw).qualified_name  # type: ignore[attr-defined]
