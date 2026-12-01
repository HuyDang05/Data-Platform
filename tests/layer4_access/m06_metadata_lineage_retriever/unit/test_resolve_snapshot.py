from __future__ import annotations

from data_platform.layer4_access.m06_metadata_lineage_retriever.application.ports import (
    AuthorityPortOutcome,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.application.resolve_snapshot import (
    ResolveSnapshot,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
    CurrentIntent,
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

SHA = "c" * 64


def _context() -> AuthorizedContext:
    return AuthorizedContext(
        "principal", "org-a", "support", VersionRef("policy", 1, SHA), ("scope",)
    )


def _binding() -> VerifiedSnapshotBinding:
    return VerifiedSnapshotBinding(
        "binding",
        "org-a",
        "scope",
        "CURRENT",
        "manifest",
        1,
        SHA,
        "receipt",
        SHA,
        "head",
        {"L3-M01": 1},
        "attestation",
    )


class Authority:
    def __init__(self, outcome: AuthorityPortOutcome) -> None:
        self.outcome = outcome
        self.calls = 0

    def resolve_current(
        self, context: object, intent: object, budget: object
    ) -> AuthorityPortOutcome:
        self.calls += 1
        return self.outcome

    def verify_pinned(
        self, context: object, intent: object, budget: object
    ) -> AuthorityPortOutcome:
        self.calls += 1
        return self.outcome

    def attest_receipt(
        self, context: object, binding: object, budget: object
    ) -> AuthorityPortOutcome:
        self.calls += 1
        return self.outcome


def test_invalid_context_makes_zero_calls() -> None:
    port = Authority(AuthorityPortOutcome("SUCCEEDED", _binding()))
    use_case = ResolveSnapshot(port, port, port)
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA),
        "AVAILABLE",
        ("RESOLVE_CURRENT",),
        ("CURRENT",),
        receipt_attestation="COMPLETE",
    )
    decision = use_case.execute(
        _context(), CurrentIntent("org-b", "scope"), capability, ExecutionBudget(1000, 500)
    )
    assert decision.status == "DENIED"
    assert port.calls == 0


def test_current_requires_matching_receipt_attestation() -> None:
    binding = _binding()
    head = Authority(AuthorityPortOutcome("SUCCEEDED", binding))
    receipt = Authority(AuthorityPortOutcome("SUCCEEDED", binding))
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA),
        "AVAILABLE",
        ("RESOLVE_CURRENT",),
        ("CURRENT",),
        receipt_attestation="COMPLETE",
    )
    decision = ResolveSnapshot(head, head, receipt).execute(
        _context(), CurrentIntent("org-a", "scope"), capability, ExecutionBudget(1000, 500)
    )
    assert decision.status == "SUCCEEDED"
    assert decision.binding == binding
    assert decision.port_call_count == 2


def test_missing_producer_capability_makes_zero_calls() -> None:
    port = Authority(AuthorityPortOutcome("SUCCEEDED", _binding()))
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA), "NOT_READY", (), (), receipt_attestation="ABSENT"
    )
    decision = ResolveSnapshot(port, port, port).execute(
        _context(), CurrentIntent("org-a", "scope"), capability, ExecutionBudget(1000, 500)
    )
    assert decision.status == "NOT_READY"
    assert port.calls == 0
