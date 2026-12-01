"""Bounded graph neighbor and path read contracts."""

from __future__ import annotations

from typing import Literal, Protocol, Self

from pydantic import Field, model_validator

from .common import (
    MAX_READ_LIMIT,
    AuthorizationContextV1,
    Direction,
    EntityType,
    MembershipState,
    NonEmptyString,
    OrganizationId,
    RelationType,
    SafeErrorV1,
    Sha256,
    StrictContract,
)


class GraphSnapshotSelectorV1(StrictContract):
    mode: Literal["CURRENT", "PINNED"]
    scope_key: NonEmptyString
    current_token: Sha256 | None = None
    manifest_id: NonEmptyString | None = None
    manifest_version: int | None = Field(default=None, ge=1)
    manifest_checksum: Sha256 | None = None

    @model_validator(mode="after")
    def exact_selector(self) -> Self:
        pinned = (self.manifest_id, self.manifest_version, self.manifest_checksum)
        if self.mode == "CURRENT" and (self.current_token is None or any(pinned)):
            raise ValueError("CURRENT requires only current_token")
        if self.mode == "PINNED" and (
            self.current_token is not None or any(v is None for v in pinned)
        ):
            raise ValueError("PINNED requires exact manifest identity")
        return self


class GraphNodeV1(StrictContract):
    stable_id: NonEmptyString
    entity_type: EntityType
    snapshot_checksum: Sha256
    artifact_id: NonEmptyString
    artifact_checksum: Sha256
    membership_state: MembershipState
    evidence_reference_ids: tuple[NonEmptyString, ...]


class GraphEdgeV1(StrictContract):
    relation_id: NonEmptyString
    relation_type: RelationType
    relation_version: int = Field(ge=1)
    relation_checksum: Sha256
    source_stable_id: NonEmptyString
    source_type: EntityType
    target_stable_id: NonEmptyString
    target_type: EntityType
    membership_state: MembershipState
    #: Pointer to what proves this relation version (the sealed L2-M05 relation record). Empty
    #: only for a version written before ``l3m03_0004`` was applied.
    evidence_reference_ids: tuple[NonEmptyString, ...] = ()


class GraphReadRequestV1(StrictContract):
    contract: Literal["data-platform.l3.m03.graph-read.v1"] = "data-platform.l3.m03.graph-read.v1"
    schema_version: Literal["1.0"] = "1.0"
    query: Literal["NEIGHBORS", "PATH"]
    organization_id: OrganizationId
    authorization: AuthorizationContextV1
    selector: GraphSnapshotSelectorV1
    anchor_stable_id: NonEmptyString
    target_stable_id: NonEmptyString | None = None
    entity_types: tuple[EntityType, ...] = ()
    relation_types: tuple[RelationType, ...] = ()
    direction: Direction = "BOTH"
    max_depth: int = Field(default=1, ge=1, le=3)
    limit: int = Field(default=50, ge=1, le=MAX_READ_LIMIT)
    cursor: str | None = Field(default=None, max_length=4096)
    timeout_ms: int = Field(default=1000, ge=10, le=5000)

    @model_validator(mode="after")
    def query_shape(self) -> Self:
        if self.query == "NEIGHBORS" and self.target_stable_id is not None:
            raise ValueError("NEIGHBORS cannot carry a target")
        if self.query == "PATH" and self.target_stable_id is None:
            raise ValueError("PATH requires a target")
        return self


class GraphPathV1(StrictContract):
    nodes: tuple[GraphNodeV1, ...] = Field(min_length=2, max_length=4)
    edges: tuple[GraphEdgeV1, ...] = Field(min_length=1, max_length=3)


class GraphReadResultV1(StrictContract):
    status: Literal["READY", "NOT_READY", "DENIED", "UNAVAILABLE"]
    nodes: tuple[GraphNodeV1, ...] = ()
    edges: tuple[GraphEdgeV1, ...] = ()
    paths: tuple[GraphPathV1, ...] = ()
    next_cursor: str | None = None
    error: SafeErrorV1 | None = None


class GraphReadPortV1(Protocol):
    def read(self, request: GraphReadRequestV1) -> GraphReadResultV1: ...


__all__ = [
    "GraphEdgeV1",
    "GraphNodeV1",
    "GraphPathV1",
    "GraphReadPortV1",
    "GraphReadRequestV1",
    "GraphReadResultV1",
    "GraphSnapshotSelectorV1",
]
