"""Stable M08 domain failures."""


class M08Error(ValueError):
    code = "L2-M08-ERROR"


class ConflictError(M08Error):
    code = "L2-REVIEW-CONFLICT"


class StaleReviewError(M08Error):
    code = "L2-REVIEW-STALE"


class UnauthorizedError(M08Error):
    code = "L2-REVIEW-UNAUTHORIZED"


class QualityConfigurationError(M08Error):
    code = "L2-QUALITY-CONFIGURATION-ERROR"


class QualityTechnicalError(M08Error):
    code = "L2-QUALITY-TECHNICAL-ERROR"


class PublicationIntegrityError(M08Error):
    code = "L2-PUBLICATION-INTEGRITY-ERROR"


class ReworkLimitError(M08Error):
    code = "L2-REWORK-LIMIT"


__all__ = [
    "ConflictError",
    "M08Error",
    "PublicationIntegrityError",
    "QualityConfigurationError",
    "QualityTechnicalError",
    "ReworkLimitError",
    "StaleReviewError",
    "UnauthorizedError",
]
