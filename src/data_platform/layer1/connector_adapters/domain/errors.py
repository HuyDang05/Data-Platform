"""Native-detail-free normalized domain failures."""

from dataclasses import dataclass
from enum import StrEnum


class ErrorCategory(StrEnum):
    CONFIG = "CONFIG"
    DNS = "DNS"
    NETWORK = "NETWORK"
    TIMEOUT = "TIMEOUT"
    TLS = "TLS"
    AUTHENTICATION = "AUTHENTICATION"
    AUTHORIZATION = "AUTHORIZATION"
    RATE_LIMIT = "RATE_LIMIT"
    PROTOCOL = "PROTOCOL"
    UNSUPPORTED = "UNSUPPORTED"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    INTERNAL = "INTERNAL"
    CANCELLED = "CANCELLED"


_RETRYABLE = frozenset(
    {ErrorCategory.DNS, ErrorCategory.NETWORK, ErrorCategory.TIMEOUT, ErrorCategory.RATE_LIMIT}
)


@dataclass(frozen=True, slots=True)
class AdapterFailure:
    code: str
    category: ErrorCategory
    message: str
    operation: str
    attempt: int
    cause_fingerprint: str
    provider_status: str | int | None = None

    @property
    def retryable(self) -> bool:
        return self.category in _RETRYABLE

    def __post_init__(self) -> None:
        if not self.code.startswith("L1-") or self.attempt < 1 or len(self.cause_fingerprint) != 64:
            raise ValueError("invalid normalized adapter failure")


class ProviderMetadataError(RuntimeError):
    """Sanitized provider failure carrying status only, never a native response body."""

    def __init__(self, status: int | None, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
