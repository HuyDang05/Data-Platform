from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain import (
    AdapterBinding,
    ReferenceAuthorization,
    SourceBinding,
    require_same_binding,
)
from data_platform.layer2.database_api_mcp_ingestion.domain.errors import (
    BindingError,
    ReferenceInactiveError,
)


def binding() -> SourceBinding:
    return SourceBinding(
        "org",
        uuid4(),
        uuid4(),
        uuid4(),
        1,
        uuid4(),
        "asset",
        AdapterBinding("mongodb", "1.0.0", "a" * 64),
        "db.collection",
        "v1",
        "MONGODB_DOCUMENTS",
    )


@pytest.mark.unit
def test_every_source_binding_component_is_fail_closed() -> None:
    expected = binding()
    require_same_binding(expected, expected)
    with pytest.raises(BindingError):
        require_same_binding(expected, replace(expected, asset_id="other"))
    with pytest.raises(BindingError):
        require_same_binding(expected, replace(expected, organization_id="foreign"))


@pytest.mark.unit
def test_read_metadata_or_expired_reference_does_not_authorize_content() -> None:
    now = datetime(2026, 10, 27, tzinfo=UTC)
    with pytest.raises(ReferenceInactiveError):
        ReferenceAuthorization(
            "ACTIVE", frozenset({"READ_METADATA"}), now + timedelta(1)
        ).require_active(now)
    with pytest.raises(ReferenceInactiveError):
        ReferenceAuthorization("ACTIVE", frozenset({"READ_PUBLISHED_ASSET"}), now).require_active(
            now
        )
