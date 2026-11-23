"""DRAFT producer filter capability proof."""

from typing import Literal

from .common import ContractVersion, ReasonCode, Sha256, StrictContract, Text

FilterDimension = Literal["SCOPE", "ASSET", "SOURCE", "CLASSIFICATION", "ROW", "FIELD", "MANIFEST"]
FilterStage = Literal["PRE_LIMIT", "PRE_TOP_K", "PRE_PATH"]
CapabilityStatus = Literal["SUPPORTED", "UNSUPPORTED", "NOT_READY"]


class FilterCapabilityProofV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    record_type: Literal["FILTER_CAPABILITY_PROOF"] = "FILTER_CAPABILITY_PROOF"
    request_id: Text
    attempt_id: Text
    context_fingerprint: Sha256
    producer_id: Text
    contract_version: ContractVersion
    contract_checksum: Sha256
    dimension: FilterDimension
    semantic_version: ContractVersion
    stage: FilterStage
    status: CapabilityStatus
    reason_code: ReasonCode


__all__ = ["CapabilityStatus", "FilterCapabilityProofV1", "FilterDimension", "FilterStage"]
