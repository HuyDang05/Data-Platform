from __future__ import annotations

from data_platform.layer4_access.m06_metadata_lineage_retriever.application.ports import (
    AuthorityPortOutcome,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.application.revalidate_snapshot import (
    RevalidateSnapshot,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
    VerifiedSnapshotBinding,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.capabilities import (
    CapabilityProof,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    ExecutionBudget,
    VersionRef,
)

SHA = "f" * 64


def _binding(version: int = 1) -> VerifiedSnapshotBinding:
    return VerifiedSnapshotBinding(
        "binding",
        "org-a",
        "scope",
        "CURRENT",
        f"manifest-{version}",
        version,
        SHA,
        "receipt",
        SHA,
        "head",
        {"L3-M01": 1},
        "attestation",
    )


class Port:
    def __init__(self, outcome: AuthorityPortOutcome) -> None:
        self.outcome = outcome
        self.calls = 0

    def revalidate(self, context: object, binding: object, budget: object) -> AuthorityPortOutcome:
        self.calls += 1
        return self.outcome


def _context() -> AuthorizedContext:
    return AuthorizedContext(
        "principal", "org-a", "support", VersionRef("policy", 1, SHA), ("scope",)
    )


def _capability() -> CapabilityProof:
    return CapabilityProof(
        VersionRef("producer", 1, SHA),
        "AVAILABLE",
        ("REVALIDATE",),
        ("CURRENT",),
        receipt_attestation="COMPLETE",
    )


def test_changed_binding_requires_whole_request_retry() -> None:
    port = Port(AuthorityPortOutcome("STILL_ELIGIBLE", _binding(2)))
    result = RevalidateSnapshot(port).execute(
        _context(), _binding(), _capability(), ExecutionBudget(1000, 500)
    )
    assert result.status == "RETRY_WHOLE_REQUEST"
    assert result.binding is None


def test_revoke_fails_closed_without_binding() -> None:
    port = Port(AuthorityPortOutcome("REVOKED", safe_detail_code="HEAD_REVOKED"))
    result = RevalidateSnapshot(port).execute(
        _context(), _binding(), _capability(), ExecutionBudget(1000, 500)
    )
    assert result.status == "REVOKED"
    assert result.binding is None
