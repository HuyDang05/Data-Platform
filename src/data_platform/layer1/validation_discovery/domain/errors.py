"""Framework-free L1-M03 domain failures."""


class M03DomainError(ValueError):
    """Base failure with a stable code and retryability hint."""

    code = "L1-M03-DOMAIN"
    retryable = False


class InvalidTransition(M03DomainError):
    code = "L1-M03-INVALID-TRANSITION"


class SnapshotMismatch(M03DomainError):
    code = "L1-M03-SNAPSHOT-MISMATCH"


class BudgetExceeded(M03DomainError):
    code = "L1-M03-BUDGET-EXCEEDED"


class CorruptReplay(M03DomainError):
    code = "L1-M03-CORRUPT-REPLAY"


class DuplicateIdentity(M03DomainError):
    code = "L1-M03-DUPLICATE-IDENTITY"


class PublicationRejected(M03DomainError):
    code = "L1-M03-PUBLICATION-REJECTED"


class ReferenceUnavailable(M03DomainError):
    code = "L1-M03-REFERENCE-UNAVAILABLE"


class ProhibitedContent(M03DomainError):
    code = "L1-M03-PROHIBITED-CONTENT"


class RetryableProviderFailure(M03DomainError):
    code = "L1-M03-PROVIDER-RETRYABLE"
    retryable = True
