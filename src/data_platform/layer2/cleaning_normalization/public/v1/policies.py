"""Immutable normalization and mapping policy contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract

from .common import InputKind


class UnicodeMode(StrEnum):
    PRESERVE = "PRESERVE"
    NFC = "NFC"
    NFKC = "NFKC"


class WhitespaceMode(StrEnum):
    PRESERVE = "PRESERVE"
    TRIM_EDGES = "TRIM_EDGES"
    COLLAPSE_INTERNAL = "COLLAPSE_INTERNAL"
    TRIM_AND_COLLAPSE = "TRIM_AND_COLLAPSE"


class CaseMode(StrEnum):
    PRESERVE = "PRESERVE"
    LOWER = "LOWER"
    UPPER = "UPPER"
    CASEFOLD = "CASEFOLD"


class UnknownFieldAction(StrEnum):
    OBSERVE_AND_REVIEW = "OBSERVE_AND_REVIEW"
    REJECT = "REJECT"


class NormalizationLimitsV1(StrictContract):
    max_fields_per_unit: int = Field(default=500, ge=1, le=1000)
    max_canonical_bytes_per_unit: int = Field(default=8 * 1024 * 1024, ge=1)
    max_field_depth: int = Field(default=64, ge=1, le=64)
    max_text_bytes: int = Field(default=1024 * 1024, ge=1)
    max_events_per_batch: int = Field(default=10_000, ge=1)
    max_observations_per_batch: int = Field(default=10_000, ge=1)
    max_duplicate_candidates: int = Field(default=10_000, ge=1)
    max_seconds_per_unit: int = Field(default=30, ge=1)
    max_expansion_ratio: int = Field(default=4, ge=1, le=4)


class NormalizationPolicyV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["NORMALIZATION_POLICY"] = "NORMALIZATION_POLICY"
    policy_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    policy_checksum: Sha256
    unicode_mode: UnicodeMode = UnicodeMode.NFC
    whitespace_mode: WhitespaceMode = WhitespaceMode.PRESERVE
    case_mode: CaseMode = CaseMode.PRESERVE
    dependency_versions: tuple[tuple[str, str], ...] = ()
    limits: NormalizationLimitsV1 = NormalizationLimitsV1()
    predecessor_checksum: Sha256 | None = None


class MappingRuleV1(StrictContract):
    rule_id: str = Field(min_length=1, max_length=128)
    rule_version: str = Field(min_length=1, max_length=64)
    source_paths: tuple[str, ...] = Field(min_length=1)
    canonical_path: str = Field(min_length=1, max_length=512)
    target_kind: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,31}$")
    enum_map: tuple[tuple[str, str], ...] = ()
    transformation_reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    required: bool = False


class MappingPolicyV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["MAPPING_POLICY"] = "MAPPING_POLICY"
    policy_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    policy_checksum: Sha256
    input_kind: InputKind
    rules: tuple[MappingRuleV1, ...] = Field(min_length=1)
    unknown_field_action: UnknownFieldAction
    predecessor_checksum: Sha256 | None = None


__all__ = [
    "CaseMode",
    "MappingPolicyV1",
    "MappingRuleV1",
    "NormalizationLimitsV1",
    "NormalizationPolicyV1",
    "UnicodeMode",
    "UnknownFieldAction",
    "WhitespaceMode",
]
