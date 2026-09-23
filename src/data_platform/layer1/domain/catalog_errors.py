"""Map catalog adapter errors to publication outcomes. No blind retry."""

from __future__ import annotations

from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_states import PublicationStatus

_RETRYABLE_CODES = frozenset(
    {
        Layer1V7ErrorCode.CATALOG_UNAVAILABLE.value,
        Layer1V7ErrorCode.CATALOG_RATE_LIMITED.value,
    }
)
_PERMANENT_CODES = frozenset(
    {
        Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value,
        Layer1V7ErrorCode.CATALOG_PAYLOAD_INVALID.value,
        Layer1V7ErrorCode.CATALOG_AUTH_ERROR.value,
        Layer1V7ErrorCode.CATALOG_PERMISSION_ERROR.value,
    }
)


def publication_status_for_catalog_error(error: PublicationContractError) -> PublicationStatus:
    code = str(error.code)
    if code == Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT.value:
        return PublicationStatus.CONFLICT
    if code in _PERMANENT_CODES:
        return PublicationStatus.FAILED
    if code in _RETRYABLE_CODES or error.retryable:
        return PublicationStatus.RETRYING
    return PublicationStatus.FAILED
