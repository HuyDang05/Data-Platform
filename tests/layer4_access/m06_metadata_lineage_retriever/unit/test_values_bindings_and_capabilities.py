from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
    VerifiedSnapshotBinding,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.capabilities import (
    CapabilityProof,
    CapabilityState,
    FilterProof,
    require_pre_read_filters,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.errors import (
    CapabilityUnavailable,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    ExecutionBudget,
    VersionRef,
)

SHA = "a" * 64


def test_authorized_context_canonicalizes_sets_and_freezes_filters() -> None:
    context = AuthorizedContext(
        "principal",
        "org-a",
        "support",
        VersionRef("policy", 1, SHA),
        ("scope-b", "scope-a", "scope-a"),
        {"ASSET": ("asset-1",)},
        ("MASK", "MASK"),
    )
    assert context.permitted_scope_keys == ("scope-a", "scope-b")
    assert context.obligation_codes == ("MASK",)
    with pytest.raises(TypeError):
        context.filters["SOURCE"] = ("source-1",)  # type: ignore[index]


def test_binding_requires_completed_eligible_attestation() -> None:
    with pytest.raises(ValueError, match="serving eligible"):
        VerifiedSnapshotBinding(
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
            receipt_state="PARTIAL",
        )


def test_capability_and_filter_proofs_fail_closed() -> None:
    producer = VersionRef("producer", 1, SHA)
    capability = CapabilityProof(
        producer,
        CapabilityState.AVAILABLE,
        ("TRACE_LINEAGE",),
        ("CURRENT",),
        ("FACT",),
    )
    capability.require("TRACE_LINEAGE", "CURRENT", "FACT")
    with pytest.raises(CapabilityUnavailable):
        capability.require("TRACE_LINEAGE", "CURRENT", "GRAPH_RELATION")
    proofs = (FilterProof("ORGANIZATION", "SUPPORTED_PRE_READ", producer),)
    with pytest.raises(CapabilityUnavailable):
        require_pre_read_filters(("ORGANIZATION", "SCOPE"), proofs)


def test_budget_enforces_initial_bounded_profile() -> None:
    assert ExecutionBudget(1000, 500).max_pages == 1
    with pytest.raises(ValueError):
        ExecutionBudget(1000, 500, max_edges=13)
