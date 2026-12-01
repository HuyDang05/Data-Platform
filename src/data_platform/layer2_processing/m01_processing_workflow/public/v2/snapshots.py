"""Profile-aware workflow snapshot contracts."""

from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import ModuleId
from data_platform.layer2_processing.m01_processing_workflow.public.v1.steps import StepOperation


class SemanticDependencyProfile(StrEnum):
    M04_ONLY = "M04_ONLY"
    M04_AND_M05 = "M04_AND_M05"


class ChunkInputProfile(StrEnum):
    DOCUMENT_TEXT = "DOCUMENT_TEXT"
    RECORD_TEXT = "RECORD_TEXT"
    SEMANTIC_TEXT = "SEMANTIC_TEXT"


class SnapshotNodeV2(StrictContract):
    node_key: str = Field(min_length=1, max_length=256)
    asset_id: str | None = Field(default=None, max_length=256)
    target_module: ModuleId
    operation: StepOperation
    activation_mode: Literal["ALWAYS", "CONDITIONAL", "DISABLED", "GATE", "AGGREGATE"]
    semantic_profile: SemanticDependencyProfile | None = None
    chunk_input_profile: ChunkInputProfile | None = None
    chunk_policy_root: Sha256 | None = None
    embedding_profile_root: Sha256 | None = None

    @model_validator(mode="after")
    def m07_profiles_are_bound_together(self) -> Self:
        is_m07 = self.target_module == "L2-M07"
        has_any = any(
            value is not None
            for value in (
                self.chunk_input_profile,
                self.chunk_policy_root,
                self.embedding_profile_root,
            )
        )
        if is_m07 and (
            self.chunk_input_profile is None
            or self.chunk_policy_root is None
            or self.embedding_profile_root is None
        ):
            raise ValueError("M07 snapshot nodes require exact chunk and embedding profiles")
        if not is_m07 and has_any:
            raise ValueError("chunk/embedding profiles belong only to M07 nodes")
        return self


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
    "ChunkInputProfile",
    "SemanticDependencyProfile",
    "SnapshotEdgeV2",
    "SnapshotNodeV2",
    "WorkflowSnapshotGraphV2",
]
