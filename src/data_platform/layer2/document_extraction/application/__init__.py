"""L2-M03 application surface without infrastructure imports."""

from .authorization import NotFoundOrUnauthorized, require_consumer, require_organization
from .commands import (
    ConsumeStep,
    ExtractNextUnit,
    MaterializeFile,
    RecoveryDecision,
    RouteFile,
    recover,
    seal_document,
)
from .models import CommandResult, RouteDecision, SealResult, UnitCommit, UnitWork, VerifiedFile
from .queries import ReadExtractionPage, SealedPageProjection
from .status import failure_status

__all__ = [
    "CommandResult",
    "ConsumeStep",
    "ExtractNextUnit",
    "MaterializeFile",
    "NotFoundOrUnauthorized",
    "ReadExtractionPage",
    "RecoveryDecision",
    "RouteDecision",
    "RouteFile",
    "SealResult",
    "SealedPageProjection",
    "UnitCommit",
    "UnitWork",
    "VerifiedFile",
    "failure_status",
    "recover",
    "require_consumer",
    "require_organization",
    "seal_document",
]
