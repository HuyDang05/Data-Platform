"""F003/US1 OpenAPI parser, profile and duplicate-key tests."""

from __future__ import annotations

import pytest

from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode
from data_platform.layer1.infrastructure.openapi.documents import parse_openapi_document

from .f003_openapi_support import (
    ANONYMOUS,
    DEADLINE,
    api_scope,
    connector,
    openapi_configuration,
)


@pytest.mark.unit
def test_empty_openapi_document_is_invalid() -> None:
    adapter, _fetcher = connector()
    with pytest.raises(CapabilityContractError) as error:
        adapter.test_connection(
            openapi_configuration("fixture://f003/openapi/variants/empty.yaml"),
            ANONYMOUS,
            api_scope(),
            deadline_at=DEADLINE,
        )
    assert error.value.code == Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID.value


@pytest.mark.unit
def test_malformed_openapi_document_is_invalid() -> None:
    adapter, _fetcher = connector()
    with pytest.raises(CapabilityContractError) as error:
        adapter.collect_metadata(
            openapi_configuration("fixture://f003/openapi/variants/malformed.yaml"),
            ANONYMOUS,
            api_scope(),
            deadline_at=DEADLINE,
        )
    assert error.value.code == Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID.value


@pytest.mark.unit
def test_unsupported_openapi_profile_is_rejected() -> None:
    adapter, _fetcher = connector()
    with pytest.raises(CapabilityContractError) as error:
        adapter.test_connection(
            openapi_configuration("fixture://f003/openapi/variants/unsupported.yaml"),
            ANONYMOUS,
            api_scope(),
            deadline_at=DEADLINE,
        )
    assert error.value.code == Layer1V3ErrorCode.CONTRACT_VERSION_UNSUPPORTED.value


@pytest.mark.unit
def test_duplicate_json_keys_are_rejected() -> None:
    with pytest.raises(CapabilityContractError) as error:
        parse_openapi_document(
            b'{"openapi":"3.1.1","openapi":"3.1.1","info":{"title":"x","version":"1"},"paths":{}}'
        )
    assert error.value.code == Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID.value
