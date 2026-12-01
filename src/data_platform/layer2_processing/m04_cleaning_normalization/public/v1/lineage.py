"""Deterministic, body-free transformation lineage contracts."""

from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class TransformationEventV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["TRANSFORMATION_EVENT"] = "TRANSFORMATION_EVENT"
    event_id: Sha256
    field_id: Sha256
    rule_id: str = Field(min_length=1, max_length=128)
    rule_version: str = Field(min_length=1, max_length=64)
    reason_code: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    ordinal: int = Field(ge=0)
    before_checksum: Sha256
    after_checksum: Sha256
    contributor_ids: tuple[str, ...] = ()
    event_checksum: Sha256


class LineageEdgeV1(StrictContract):
    source_node_id: str = Field(min_length=1, max_length=512)
    target_node_id: str = Field(min_length=1, max_length=512)
    edge_kind: Literal["SOURCE_TO_EVENT", "EVENT_TO_FIELD", "FIELD_TO_DERIVED"]
    ordinal: int = Field(ge=0)


class TransformationLineageV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["TRANSFORMATION_LINEAGE"] = "TRANSFORMATION_LINEAGE"
    event_ids: tuple[Sha256, ...]
    edges: tuple[LineageEdgeV1, ...]
    lineage_root: Sha256

    @model_validator(mode="after")
    def deterministic_graph(self) -> "TransformationLineageV1":
        if len(self.event_ids) != len(set(self.event_ids)):
            raise ValueError("event ids must be unique")
        pairs = [(item.source_node_id, item.target_node_id, item.ordinal) for item in self.edges]
        if len(pairs) != len(set(pairs)):
            raise ValueError("lineage edges must be unique")
        if any(item.source_node_id == item.target_node_id for item in self.edges):
            raise ValueError("lineage self-cycle is forbidden")
        return self


__all__ = ["LineageEdgeV1", "TransformationEventV1", "TransformationLineageV1"]
