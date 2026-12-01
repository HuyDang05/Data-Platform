from __future__ import annotations

from data_platform.layer4_access.m06_metadata_lineage_retriever.application.ports import (
    LineagePortOutcome,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.application.trace_lineage import (
    TraceTypedLineage,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
    VerifiedSnapshotBinding,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.capabilities import (
    CapabilityProof,
    FilterProof,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.references import (
    ExactReference,
    TypedReference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    ExecutionBudget,
    VersionRef,
)

SHA = "e" * 64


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


def _reference() -> TypedReference:
    return TypedReference(
        ExactReference("FACT", "fact", 1, SHA),
        ExactReference("ARTIFACT", "artifact", 1, SHA),
        ("evidence",),
        ("source",),
    )


class Port:
    def __init__(self, resolve: LineagePortOutcome, read: LineagePortOutcome) -> None:
        self.resolve, self.read = resolve, read
        self.resolve_calls = self.read_calls = 0

    def resolve_reference(self, request: object) -> LineagePortOutcome:
        self.resolve_calls += 1
        return self.resolve

    def read_lineage(self, request: object) -> LineagePortOutcome:
        self.read_calls += 1
        return self.read


def test_unsupported_anchor_fails_before_producer_call() -> None:
    port = Port(LineagePortOutcome("SUCCEEDED_COMPLETE"), LineagePortOutcome("SUCCEEDED_COMPLETE"))
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA),
        "AVAILABLE",
        ("TRACE_LINEAGE",),
        ("CURRENT",),
        ("GRAPH_NODE",),
    )
    proofs = (
        FilterProof("ORGANIZATION", "SUPPORTED_PRE_READ", capability.producer),
        FilterProof("SCOPE", "SUPPORTED_PRE_READ", capability.producer),
    )
    result = TraceTypedLineage(port, port).execute(
        _context(),
        _binding(),
        _reference(),
        "SEMANTIC_FACT",
        "UPSTREAM",
        capability,
        proofs,
        ExecutionBudget(1000, 500),
    )
    assert result.status == "STORE_UNAVAILABLE"
    assert port.resolve_calls == port.read_calls == 0


def test_reference_must_resolve_before_lineage_read() -> None:
    port = Port(LineagePortOutcome("REFERENCE_MISSING"), LineagePortOutcome("SUCCEEDED_COMPLETE"))
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA), "AVAILABLE", ("TRACE_LINEAGE",), ("CURRENT",), ("FACT",)
    )
    proofs = (
        FilterProof("ORGANIZATION", "SUPPORTED_PRE_READ", capability.producer),
        FilterProof("SCOPE", "SUPPORTED_PRE_READ", capability.producer),
    )
    result = TraceTypedLineage(port, port).execute(
        _context(),
        _binding(),
        _reference(),
        "SEMANTIC_FACT",
        "UPSTREAM",
        capability,
        proofs,
        ExecutionBudget(1000, 500),
    )
    assert result.status == "REFERENCE_MISSING"
    assert (port.resolve_calls, port.read_calls) == (1, 0)
