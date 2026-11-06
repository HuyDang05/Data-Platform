"""Profile-aware workflow snapshot contracts."""

from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2.processing_workflow.public.v1.common import ModuleId
from data_platform.layer2.processing_workflow.public.v1.steps import StepOperation


class SemanticDependencyProfile(StrEnum):
    M04_ONLY = "M04_ONLY"
    M04_AND_M05 = "M04_AND_M05"


class SnapshotNodeV2(StrictContract):
    node_key: str = Field(min_length=1, max_length=256)
    asset_id: str | None = Field(default=None, max_length=256)
    target_module: ModuleId
    operation: StepOperation
    activation_mode: Literal["ALWAYS", "CONDITIONAL", "DISABLED", "GATE", "AGGREGATE"]
    semantic_profile: SemanticDependencyProfile | None = None


class SnapshotEdgeV2(StrictContract):
    predecessor: str = Field(min_length=1, max_length=256)
    successor: str = Field(min_length=1, max_length=256)


class WorkflowSnapshotGraphV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    snapshot_id: UUID
    run_id: UUID
    nodes: tuple[SnapshotNodeV2, ...] = Field(min_length=1)
    edges: tuple[SnapshotEdgeV2, ...]
    aggregate_quality_node: str | None = Field(default=None, max_length=256)
    checksum: Sha256

    @model_validator(mode="after")
    def graph_is_exact(self) -> Self:
        keys = [node.node_key for node in self.nodes]
        if len(set(keys)) != len(keys):
            raise ValueError("snapshot node keys must be unique")
        known = set(keys)
        if any(edge.predecessor not in known or edge.successor not in known for edge in self.edges):
            raise ValueError("snapshot edge references an unknown node")
        quality_nodes = [n for n in self.nodes if n.target_module == "L2-M08"]
        if self.aggregate_quality_node is None:
            if quality_nodes:
                raise ValueError("quality nodes require aggregate_quality_node")
        elif (
            self.aggregate_quality_node not in known
            or len(quality_nodes) != 1
            or quality_nodes[0].node_key != self.aggregate_quality_node
            or quality_nodes[0].asset_id is not None
        ):
            raise ValueError("M08 must be one run-level aggregate node")
        return self


__all__ = [
    "SemanticDependencyProfile",
    "SnapshotEdgeV2",
    "SnapshotNodeV2",
    "WorkflowSnapshotGraphV2",
]
