from __future__ import annotations

import pytest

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
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.execution import (
    Execution,
    ExecutionState,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.lineage import (
    SourceLocator,
    VerifiedLineageNode,
    validate_graph,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.references import (
    ExactReference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    AvailabilityValue,
    ExecutionBudget,
    VersionRef,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure import (
    L3LineageAdapter,
)

SHA = "a" * 64


def _binding() -> VerifiedSnapshotBinding:
    return VerifiedSnapshotBinding(
        "binding",
        "org-a",
        "scope-a",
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


def test_ac14_exact_repeat_is_detected_and_execution_is_terminally_immutable() -> None:
    ref = ExactReference("GRAPH_NODE", "node", 1, SHA)
    producer = VersionRef("graph", 1, SHA)
    node = VerifiedLineageNode(ref, producer, "org-a", "scope-a", "manifest")
    with pytest.raises(ValueError, match="duplicate"):
        validate_graph(
            (node, node),
            (),
            organization_id="org-a",
            scope_key="scope-a",
            manifest_id="manifest",
            max_edges=1,
        )
    terminal = Execution().move(ExecutionState.VALIDATING_CONTEXT).finish("DENIED")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="terminal"):
        terminal.counted(call=True)


def test_ac15_different_versions_are_distinct_and_fixed_locator_is_deterministic() -> None:
    v1 = ExactReference("CITATION", "citation", 1, SHA)
    v2 = ExactReference("CITATION", "citation", 2, SHA)
    locator = SourceLocator("PDF", (("span", AvailabilityValue("PRESENT", "é:4-8")),))
    assert v1 != v2
    assert locator == SourceLocator("PDF", (("span", AvailabilityValue("PRESENT", "é:4-8")),))
    assert locator.fields[0][1].value == "é:4-8"


def test_ac16_missing_dependency_and_timeout_are_operational_not_evidence() -> None:
    missing = L3LineageAdapter().read_lineage(None)  # type: ignore[arg-type]
    timed = L3LineageAdapter(
        read=lambda _: (_ for _ in ()).throw(TimeoutError("late content"))
    ).read_lineage(None)  # type: ignore[arg-type]
    assert missing.status == "STORE_UNAVAILABLE"
    assert timed.status == "STORE_UNAVAILABLE"
    assert not missing.chains and not timed.chains


def test_ac19_midflight_revoke_discards_prior_success() -> None:
    class Port:
        def revalidate(
            self, context: object, binding: object, budget: object
        ) -> AuthorityPortOutcome:
            return AuthorityPortOutcome("REVOKED", safe_detail_code="HEAD_REVOKED")

    context = AuthorizedContext(
        "principal", "org-a", "audit", VersionRef("policy", 1, SHA), ("scope-a",)
    )
    capability = CapabilityProof(
        VersionRef("head", 1, SHA),
        "AVAILABLE",
        ("REVALIDATE",),
        ("CURRENT",),
        receipt_attestation="COMPLETE",
    )
    decision = RevalidateSnapshot(Port()).execute(
        context, _binding(), capability, ExecutionBudget(1000, 500)
    )
    assert decision.status == "REVOKED"
    assert decision.binding is None
