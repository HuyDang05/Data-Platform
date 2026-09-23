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


class Layer1V3ErrorCode(StrEnum):
    SOURCE_CONFIG_INVALID = "SOURCE_CONFIG_INVALID"
    SOURCE_VERSION_CONFLICT = "SOURCE_VERSION_CONFLICT"
    SOURCE_DISABLED = "SOURCE_DISABLED"
    UPSTREAM_RATE_LIMITED = "UPSTREAM_RATE_LIMITED"
    UPSTREAM_UNAVAILABLE = "UPSTREAM_UNAVAILABLE"
    SCOPE_VIOLATION = "SCOPE_VIOLATION"
    CONTRACT_VERSION_UNSUPPORTED = "CONTRACT_VERSION_UNSUPPORTED"
    OPENAPI_DOCUMENT_INVALID = "OPENAPI_DOCUMENT_INVALID"
    OPENAPI_REFERENCE_UNRESOLVED = "OPENAPI_REFERENCE_UNRESOLVED"
    OPENAPI_REFERENCE_BLOCKED = "OPENAPI_REFERENCE_BLOCKED"
    OPENAPI_DOCUMENT_TOO_LARGE = "OPENAPI_DOCUMENT_TOO_LARGE"
    MCP_PROTOCOL_ERROR = "MCP_PROTOCOL_ERROR"
    MCP_CAPABILITY_DISCOVERY_ERROR = "MCP_CAPABILITY_DISCOVERY_ERROR"
    MCP_CAPABILITY_INVALID = "MCP_CAPABILITY_INVALID"
    MCP_SCOPE_NOT_ALLOWED = "MCP_SCOPE_NOT_ALLOWED"
    TOOL_INVOCATION_NOT_APPROVED = "TOOL_INVOCATION_NOT_APPROVED"
    RESPONSE_TOO_LARGE = "RESPONSE_TOO_LARGE"
    DISCOVERY_INCOMPLETE = "DISCOVERY_INCOMPLETE"


class Layer1V4ErrorCode(StrEnum):
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    DOCUMENT_VERSION_NOT_FOUND = "DOCUMENT_VERSION_NOT_FOUND"
    DOCUMENT_FORMAT_UNSUPPORTED = "DOCUMENT_FORMAT_UNSUPPORTED"
    DOCUMENT_TOO_LARGE = "DOCUMENT_TOO_LARGE"
    CONTENT_REFERENCE_UNAVAILABLE = "CONTENT_REFERENCE_UNAVAILABLE"
    CHECKSUM_MISMATCH = "CHECKSUM_MISMATCH"
    PARSE_FAILED = "PARSE_FAILED"
    PARSE_BLOCKED = "PARSE_BLOCKED"
    NO_EXTRACTABLE_TEXT = "NO_EXTRACTABLE_TEXT"
    CHUNKING_FAILED = "CHUNKING_FAILED"
    EMBEDDING_BLOCKED_BY_POLICY = "EMBEDDING_BLOCKED_BY_POLICY"
    EMBEDDING_FAILED = "EMBEDDING_FAILED"
    INDEX_BUILD_FAILED = "INDEX_BUILD_FAILED"
    INDEX_VERSION_CONFLICT = "INDEX_VERSION_CONFLICT"
    CONTEXT_NOT_FOUND = "CONTEXT_NOT_FOUND"
    ACCESS_FILTERED = "ACCESS_FILTERED"
    CONTRACT_VERSION_UNSUPPORTED = "CONTRACT_VERSION_UNSUPPORTED"


class Layer1V5ErrorCode(StrEnum):
    ASSET_NOT_FOUND = "ASSET_NOT_FOUND"
    ASSET_VERSION_NOT_FOUND = "ASSET_VERSION_NOT_FOUND"
    CLASSIFICATION_INPUT_INVALID = "CLASSIFICATION_INPUT_INVALID"
    CLASSIFICATION_INPUT_VERSION_CONFLICT = "CLASSIFICATION_INPUT_VERSION_CONFLICT"
    CONTEXT_PACKAGE_INVALID = "CONTEXT_PACKAGE_INVALID"
    CONTEXT_NOT_FOUND = "CONTEXT_NOT_FOUND"
    EVIDENCE_INVALID = "EVIDENCE_INVALID"
    GLOSSARY_UNAVAILABLE = "GLOSSARY_UNAVAILABLE"
    GLOSSARY_VERSION_UNSUPPORTED = "GLOSSARY_VERSION_UNSUPPORTED"
    RULE_EVALUATION_FAILED = "RULE_EVALUATION_FAILED"
    SAFETY_CHECK_FAILED = "SAFETY_CHECK_FAILED"
    LLM_BLOCKED_BY_POLICY = "LLM_BLOCKED_BY_POLICY"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    LLM_RATE_LIMITED = "LLM_RATE_LIMITED"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_OUTPUT_INVALID = "LLM_OUTPUT_INVALID"
    UNMAPPED_TERM = "UNMAPPED_TERM"
    CLASSIFICATION_CONFLICT = "CLASSIFICATION_CONFLICT"
    CONTRACT_VERSION_UNSUPPORTED = "CONTRACT_VERSION_UNSUPPORTED"
    UPSTREAM_UNAVAILABLE = "UPSTREAM_UNAVAILABLE"
    CANCELLED = "CANCELLED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Layer1V6ErrorCode(StrEnum):
    REVIEW_TASK_NOT_FOUND = "REVIEW_TASK_NOT_FOUND"
    REVIEW_TASK_NOT_DECIDABLE = "REVIEW_TASK_NOT_DECIDABLE"
    REVIEW_ALREADY_DECIDED = "REVIEW_ALREADY_DECIDED"
    REVIEW_SCOPE_DENIED = "REVIEW_SCOPE_DENIED"
    REVIEWER_NOT_ELIGIBLE = "REVIEWER_NOT_ELIGIBLE"
    REVIEW_ASSIGNMENT_REQUIRED = "REVIEW_ASSIGNMENT_REQUIRED"
    REVIEW_VERSION_CONFLICT = "REVIEW_VERSION_CONFLICT"
    REASON_REQUIRED = "REASON_REQUIRED"
    INVALID_REVIEW_ACTION = "INVALID_REVIEW_ACTION"
    INVALID_CORRECTION = "INVALID_CORRECTION"
    GLOSSARY_TERM_INVALID = "GLOSSARY_TERM_INVALID"
    OWNER_REFERENCE_INVALID = "OWNER_REFERENCE_INVALID"
    RETENTION_POLICY_INVALID = "RETENTION_POLICY_INVALID"
    ASSET_VERSION_STALE = "ASSET_VERSION_STALE"
    PROPOSAL_VERSION_STALE = "PROPOSAL_VERSION_STALE"
    EVIDENCE_STALE = "EVIDENCE_STALE"
    CONTEXT_REFRESH_REQUIRED = "CONTEXT_REFRESH_REQUIRED"
    AUDIT_WRITE_FAILED = "AUDIT_WRITE_FAILED"
    CONTRACT_VERSION_UNSUPPORTED = "CONTRACT_VERSION_UNSUPPORTED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Layer1V7ErrorCode(StrEnum):
    PUBLICATION_NOT_ELIGIBLE = "PUBLICATION_NOT_ELIGIBLE"
    PUBLICATION_VERSION_CONFLICT = "PUBLICATION_VERSION_CONFLICT"
    ASSET_VERSION_NOT_FOUND = "ASSET_VERSION_NOT_FOUND"
    ASSET_STALE = "ASSET_STALE"
    ASSET_BLOCKED = "ASSET_BLOCKED"
    TENANT_SCOPE_VIOLATION = "TENANT_SCOPE_VIOLATION"
    CATALOG_MAPPING_UNSUPPORTED = "CATALOG_MAPPING_UNSUPPORTED"
    CATALOG_PAYLOAD_INVALID = "CATALOG_PAYLOAD_INVALID"
    CATALOG_AUTH_ERROR = "CATALOG_AUTH_ERROR"
    CATALOG_PERMISSION_ERROR = "CATALOG_PERMISSION_ERROR"
    CATALOG_RATE_LIMITED = "CATALOG_RATE_LIMITED"
    CATALOG_UNAVAILABLE = "CATALOG_UNAVAILABLE"
    CATALOG_ETAG_CONFLICT = "CATALOG_ETAG_CONFLICT"
    CATALOG_WRITE_AMBIGUOUS = "CATALOG_WRITE_AMBIGUOUS"
    OUTBOX_DELIVERY_FAILED = "OUTBOX_DELIVERY_FAILED"
    PROCESSING_PLAN_INVALID = "PROCESSING_PLAN_INVALID"
    PROCESSING_PLAN_NOT_READY = "PROCESSING_PLAN_NOT_READY"
    CONTRACT_VERSION_UNSUPPORTED = "CONTRACT_VERSION_UNSUPPORTED"
    RECONCILIATION_DRIFT_DETECTED = "RECONCILIATION_DRIFT_DETECTED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class Layer1Error(PlatformError):
    """Base error whose message and details are safe at a public boundary."""

    def __init__(
        self,
        *,
        code: (
            Layer1ErrorCode
            | Layer1V2ErrorCode
            | Layer1V3ErrorCode
            | Layer1V4ErrorCode
            | Layer1V5ErrorCode
            | Layer1V6ErrorCode
            | Layer1V7ErrorCode
        ),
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


class DocumentationContextError(Layer1Error):
    def __init__(
        self,
        code: Layer1V4ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )


class PublicationContractError(Layer1Error):
    def __init__(
        self,
        code: Layer1V7ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )


class ReviewContractError(Layer1Error):
    def __init__(
        self,
        code: Layer1V6ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )


class ClassificationContractError(Layer1Error):
    def __init__(
        self,
        code: Layer1V5ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )


class CapabilityContractError(Layer1Error):
    def __init__(
        self,
        code: Layer1V3ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )
