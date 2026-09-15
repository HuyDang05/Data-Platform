"""Stable safe errors owned by the F001 Layer 1 contract."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum

from data_platform.shared.kernel.errors import ErrorDetail, PlatformError


class Layer1ErrorCode(StrEnum):
    CONFIG_ERROR = "CONFIG_ERROR"
    AUTH_ERROR = "AUTH_ERROR"
    PERMISSION_ERROR = "PERMISSION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
    METADATA_COLLECTION_ERROR = "METADATA_COLLECTION_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Layer1V2ErrorCode(StrEnum):
    CONNECTOR_NOT_REGISTERED = "CONNECTOR_NOT_REGISTERED"


class Layer1Error(PlatformError):
    """Base error whose message and details are safe at a public boundary."""

    def __init__(
        self,
        *,
        code: Layer1ErrorCode | Layer1V2ErrorCode,
        message: str,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=code.value,
            message=message,
            retryable=retryable,
            details=details,
        )


class ConfigurationError(Layer1Error):
    def __init__(
        self,
        message: str = "Source configuration is invalid",
        *,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(code=Layer1ErrorCode.CONFIG_ERROR, message=message, details=details)


class SourceAuthenticationError(Layer1Error):
    def __init__(self, message: str = "Source authentication failed") -> None:
        super().__init__(code=Layer1ErrorCode.AUTH_ERROR, message=message)


class SourcePermissionError(Layer1Error):
    def __init__(self, message: str = "Required source metadata is not readable") -> None:
        super().__init__(code=Layer1ErrorCode.PERMISSION_ERROR, message=message)


class ResourceNotFoundError(Layer1Error):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(code=Layer1ErrorCode.NOT_FOUND, message=message)


class ConflictError(Layer1Error):
    def __init__(
        self,
        message: str = "Resource conflicts with existing state",
        *,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(code=Layer1ErrorCode.CONFLICT, message=message, details=details)


class DependencyUnavailableError(Layer1Error):
    def __init__(self, message: str = "Source dependency is temporarily unavailable") -> None:
        super().__init__(
            code=Layer1ErrorCode.DEPENDENCY_UNAVAILABLE,
            message=message,
            retryable=True,
        )


class MetadataCollectionError(Layer1Error):
    def __init__(self, message: str = "Technical metadata collection failed") -> None:
        super().__init__(code=Layer1ErrorCode.METADATA_COLLECTION_ERROR, message=message)


class InternalLayer1Error(Layer1Error):
    def __init__(self, message: str = "Layer 1 operation failed") -> None:
        super().__init__(code=Layer1ErrorCode.INTERNAL_ERROR, message=message)


class ConnectorNotRegisteredError(Layer1Error):
    def __init__(self, source_type: str) -> None:
        super().__init__(
            code=Layer1V2ErrorCode.CONNECTOR_NOT_REGISTERED,
            message="Source connector is not available",
            details={"source_type": source_type},
        )
