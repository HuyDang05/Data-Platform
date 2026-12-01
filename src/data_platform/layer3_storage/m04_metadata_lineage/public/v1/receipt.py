from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import OrganizationId, Sha256, StrictPublicContract, Text


class StoreVerificationV1(StrictPublicContract):
    store_module: Literal["L3-M01", "L3-M02", "L3-M03"]
    state: Literal["NOT_APPLICABLE", "PENDING", "VERIFIED", "FAILED"]
    item_count: int = Field(ge=0)
    item_root: Sha256
    projection_version: int | None = Field(default=None, ge=0)


class MaterializationReceiptV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.materialization-receipt.v1"] = (
        "data-platform.l3.m04.materialization-receipt.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    receipt_id: Text
    receipt_checksum: Sha256
    scope_key: Text
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    manifest_checksum: Sha256
    manifest_completeness: Literal["COMPLETE", "PARTIAL"]
    state: Literal["PENDING", "PARTIAL_FAILED", "FAILED_INTEGRITY", "COMPLETED", "REVOKED"]
    required_entry_count: int = Field(ge=0)
    verified_entry_count: int = Field(ge=0)
    failed_entry_count: int = Field(ge=0)
    omissions: dict[str, int]
    store_results: tuple[StoreVerificationV1, ...] = Field(max_length=3)
    reference_root: Sha256
    evidence_root: Sha256
    lineage_root: Sha256
    correlation_id: Text | None = None
    started_at: datetime
    finished_at: datetime | None = None
    safe_errors: tuple[str, ...] = Field(default=(), max_length=100)

    @model_validator(mode="after")
    def completed_is_verified(self) -> Self:
        if self.state == "COMPLETED" and (
            self.verified_entry_count != self.required_entry_count
            or self.failed_entry_count
            or any(item.state not in {"VERIFIED", "NOT_APPLICABLE"} for item in self.store_results)
        ):
            raise ValueError("completed receipt requires all required entries and stores verified")
        return self


__all__ = ["MaterializationReceiptV1", "StoreVerificationV1"]
