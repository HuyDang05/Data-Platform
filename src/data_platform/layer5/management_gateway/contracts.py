"""Strict browser-safe gateway transport contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page(StrictModel):
    items: list[dict[str, Any]]
    next_cursor: str | None = None


class CommandRequest(StrictModel):
    source_id: UUID | None = None
    config_version_id: UUID | None = None
    candidate_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class AcceptedCommand(StrictModel):
    resource_id: UUID
    status: Literal["QUEUED"] = "QUEUED"


class Layer3SyncStoreView(StrictModel):
    store_module: Literal["L3-M01", "L3-M02", "L3-M03"]
    total: int = Field(ge=0)
    verified: int = Field(ge=0)
    pending: int = Field(ge=0)
    failed: int = Field(ge=0)


class Layer3SyncJobView(StrictModel):
    """One manifest version being (or already) materialized by Layer 3."""

    job_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int = Field(ge=1)
    state: str
    phase: str | None = None
    planned_entry_count: int = Field(ge=0)
    stores: tuple[Layer3SyncStoreView, ...] = ()
    created_at: datetime
    updated_at: datetime


class Layer3StatusView(StrictModel):
    capability: Literal[
        "NOT_CONFIGURED", "NOT_MIGRATED", "WAITING_FOR_DEPENDENCY", "DEGRADED", "AVAILABLE"
    ]
    queue_depth: int = Field(ge=0)
    retryable_jobs: int = Field(ge=0)
    integrity_failures: int = Field(ge=0)
    publish_to_receipt_lag_ms: int | None = Field(default=None, ge=0)
    publish_to_current_lag_ms: int | None = Field(default=None, ge=0)
    store_health: dict[str, Literal["NOT_CONFIGURED", "UP", "DEGRADED", "DOWN"]]
    safe_error_codes: tuple[str, ...] = ()
    jobs: tuple[Layer3SyncJobView, ...] = ()


class Layer3ResyncRequest(StrictModel):
    mode: Literal["VERIFY_ONLY", "REPAIR", "REBUILD_TEST"]
    reason_code: str = Field(min_length=1, max_length=128)
    scope_key: str | None = Field(default=None, max_length=512)
    manifest_id: str | None = Field(default=None, max_length=512)


class Layer3ResyncAccepted(StrictModel):
    resync_id: str
    state: Literal["ACCEPTED", "RUNNING", "COMPLETED", "FAILED", "REBUILD_NOT_POSSIBLE"]
    safe_error_code: str | None = None


class LineageTraceRequest(StrictModel):
    """Bounded multi-hop lineage trace over L3-M04 one-hop pages (read only)."""

    anchor_kind: Literal[
        "MANIFEST", "ARTIFACT", "ENTITY", "CHUNK", "CLAIM", "CATALOG_OBJECT", "SOURCE_REFERENCE"
    ]
    #: Typed lineage node id, e.g. ``m08-manifest:<id>@<version>`` or ``l2-artifact:<id>@<v>``.
    anchor_id: str = Field(min_length=1, max_length=512)
    direction: Literal["UPSTREAM", "DOWNSTREAM", "BOTH"] = "BOTH"
    #: Hops to expand from the anchor (each hop is one L3-M04 page per frontier node).
    depth: int = Field(default=1, ge=1, le=4)
    #: Edges per L3-M04 page (one node, one direction).
    limit: int = Field(default=100, ge=1, le=500)
    #: Upper bound on returned nodes; the trace stops expanding once reached.
    max_nodes: int = Field(default=300, ge=1, le=500)
    #: Continue the anchor's first-hop page (``next_cursor`` of a previous trace).
    cursor: str | None = Field(default=None, max_length=4096)
    scope_key: str | None = Field(default=None, max_length=512)
