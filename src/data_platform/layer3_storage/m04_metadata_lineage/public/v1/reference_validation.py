from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import OrganizationId, Sha256, StrictPublicContract, Text


class ReferenceValidationReceiptV1(StrictPublicContract):
    contract: Literal["data-platform.l3.m04.reference-validation-receipt.v1"] = (
        "data-platform.l3.m04.reference-validation-receipt.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: OrganizationId
    receipt_id: Text
    receipt_checksum: Sha256
    manifest_id: Text
    manifest_version: int = Field(ge=1)
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    reference_ids: tuple[Text, ...] = Field(min_length=1, max_length=500)
    reference_set_root: Sha256
    state: Literal["VALID", "PARTIAL", "INVALID"]
    resolved_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    invalid_count: int = Field(ge=0)
    missing_codes: tuple[str, ...] = Field(default=(), max_length=100)
    issued_at: datetime
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def counts_match(self) -> Self:
        if self.resolved_count + self.missing_count + self.invalid_count != len(self.reference_ids):
            raise ValueError("reference validation counts must match reference_ids")
        return self


__all__ = ["ReferenceValidationReceiptV1"]
