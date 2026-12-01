from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.errors import OutcomeStatus
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.execution import (
    Execution,
    ExecutionState,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.lineage import (
    VerifiedLineageEdge,
    VerifiedLineageNode,
    validate_graph,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.references import (
    ExactReference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import VersionRef

SHA = "b" * 64


def test_execution_follows_state_machine_and_terminal_is_immutable() -> None:
    execution = Execution().move(ExecutionState.VALIDATING_CONTEXT)
    execution = execution.move(ExecutionState.CHECKING_CAPABILITY).move(ExecutionState.MAPPING)
    execution = execution.move(ExecutionState.READING).counted(attempt=True, call=True)
    execution = execution.move(ExecutionState.VALIDATING_PRODUCER).move(ExecutionState.CLASSIFYING)
    execution = execution.finish(OutcomeStatus.SUCCEEDED_COMPLETE)
    assert (execution.attempts, execution.calls, execution.state) == (1, 1, ExecutionState.TERMINAL)
    with pytest.raises(ValueError, match="immutable"):
        execution.counted(call=True)


def test_invalid_transition_fails() -> None:
    with pytest.raises(ValueError, match="transition"):
        Execution().move(ExecutionState.READING)


def test_graph_rejects_cross_snapshot_or_orphan_and_enforces_edge_bound() -> None:
    producer = VersionRef("producer", 1, SHA)
    left = ExactReference("GRAPH_NODE", "left", 1, SHA)
    right = ExactReference("GRAPH_NODE", "right", 1, SHA)
    nodes = (
        VerifiedLineageNode(left, producer, "org-a", "scope", "manifest"),
        VerifiedLineageNode(right, producer, "org-a", "scope", "manifest"),
    )
    edge = VerifiedLineageEdge("edge", "RELATES", left, right, SHA)
    validate_graph(
        nodes,
        (edge,),
        organization_id="org-a",
        scope_key="scope",
        manifest_id="manifest",
        max_edges=1,
    )
    with pytest.raises(ValueError, match="budget"):
        validate_graph(
            nodes,
            (edge,),
            organization_id="org-a",
            scope_key="scope",
            manifest_id="manifest",
            max_edges=0,
        )
    with pytest.raises(ValueError, match="cross-snapshot"):
        validate_graph(
            nodes,
            (edge,),
            organization_id="org-b",
            scope_key="scope",
            manifest_id="manifest",
            max_edges=1,
        )
