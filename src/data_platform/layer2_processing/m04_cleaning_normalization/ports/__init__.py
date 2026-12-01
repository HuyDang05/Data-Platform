"""L2-M04 application ports."""

from .audit import AuditFact, AuditSink
from .content import NormalizationContentStore
from .messaging import StatusIntent, StatusPublisher
from .persistence import (
    CommandReceipt,
    DuplicateEvidence,
    NormalizationEvidence,
    NormalizationStore,
    NormalizationUnitOfWork,
    OutputVersionReceipt,
    RejectedRecordEvidence,
    UnitOfWorkFactory,
    UnitReceipt,
)
from .policies import PolicyAssignment, PolicyCatalog
from .runtime import Clock, DeadlineGuard, IdGenerator
from .upstream import UpstreamNormalizationInputs

__all__ = [
    "AuditFact",
    "AuditSink",
    "Clock",
    "CommandReceipt",
    "DeadlineGuard",
    "DuplicateEvidence",
    "IdGenerator",
    "NormalizationContentStore",
    "NormalizationEvidence",
    "NormalizationStore",
    "NormalizationUnitOfWork",
    "OutputVersionReceipt",
    "PolicyAssignment",
    "PolicyCatalog",
    "RejectedRecordEvidence",
    "StatusIntent",
    "StatusPublisher",
    "UnitOfWorkFactory",
    "UnitReceipt",
    "UpstreamNormalizationInputs",
]
