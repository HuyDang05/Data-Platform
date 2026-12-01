"""M04 → store route dispatch and store → M04 route result contracts."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import OrganizationId, Sha256, StrictPublicContract, Text

GroupKind = Literal[
    "NORMALIZED_TEXT",
    "NORMALIZED_RECORDS",
    "ENTITY_RESOLUTION",
    "SEMANTIC_ARTIFACTS",
    "CHUNK_SETS",
    "EMBEDDING_SETS",
]
StoreModuleV1 = Literal["L3-M01", "L3-M02", "L3-M03"]


class RouteReferenceReceiptV1(StrictPublicContract):
    """Pointer to the M04 reference receipt every store page must present."""

    receipt_id: Sha256
    receipt_checksum: Sha256
    reference_set_root: Sha256


class MaterializationRouteV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.materialization-route.v1"] = (
        "data-platform.l3.m04.materialization-route.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    correlation_id: Text
    job_id: Sha256
    route_id: Sha256
    attempt: int = Field(ge=0)
    target_module: StoreModuleV1
    group_kind: GroupKind
    producer_module: Literal["L2-M04", "L2-M05", "L2-M06", "L2-M07"]
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    artifact_checksum: Sha256
    source_reference_ids: tuple[Text, ...] = Field(default=(), max_length=32)
    reference_validation_receipt: RouteReferenceReceiptV1


class RouteResultV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.route-result.v1"] = (
        "data-platform.l3.m04.route-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    route_id: Sha256
    store_module: StoreModuleV1
    attempt: int = Field(ge=0)
    state: Literal["VERIFIED", "FAILED_RETRYABLE", "FAILED_INTEGRITY"]
    item_count: int = Field(default=0, ge=0)
    item_root: Sha256 | None = None
    safe_error_code: str | None = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def outcome_is_complete(self) -> Self:
        if self.state == "VERIFIED" and (self.item_root is None or self.safe_error_code):
            raise ValueError("a verified route needs item_root and no error code")
        if self.state != "VERIFIED" and self.safe_error_code is None:
            raise ValueError("a failed route needs a safe error code")
        return self


#: Seed of the per-route progress chain (no page committed yet).
ROUTE_CHAIN_SEED = "0" * 64


def chain_route_root(previous: str, page_root: str) -> str:
    """Fold one committed page root into the route progress chain.

    Stores acknowledge the chain value as the M04 checkpoint root, so a resumed route continues
    from ``(last page, chain root, count)`` without re-writing or re-hashing earlier pages.
    """
    return sha256(f"l3-route-chain-v1{previous}{page_root}".encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class RouteCheckpointV1:
    """The durable M04 progress of one route (last acknowledged page and its chain root)."""

    last_page: int
    chain_root: str
    item_count: int

    @classmethod
    def start(cls) -> "RouteCheckpointV1":
        return cls(0, ROUTE_CHAIN_SEED, 0)


class RouteResultAckV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.route-result-ack.v1"] = (
        "data-platform.l3.m04.route-result-ack.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    route_id: Sha256
    status: Literal["ACCEPTED", "UNCHANGED", "STALE", "IGNORED"]
    job_phase: str | None = Field(default=None, max_length=32)


__all__ = [
    "ROUTE_CHAIN_SEED",
    "MaterializationRouteV1",
    "RouteCheckpointV1",
    "RouteReferenceReceiptV1",
    "RouteResultAckV1",
    "RouteResultV1",
    "chain_route_root",
]
