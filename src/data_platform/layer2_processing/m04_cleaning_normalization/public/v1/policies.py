"""Immutable normalization and mapping policy contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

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
    IGNORE = "IGNORE"


class InvalidValueAction(StrEnum):
    OBSERVE = "OBSERVE"
    REJECT_RECORD = "REJECT_RECORD"
    FAIL_BATCH = "FAIL_BATCH"


class TextOptionsV1(StrictContract):
    unicode_mode: UnicodeMode | None = None
    whitespace_mode: WhitespaceMode | None = None
    case_mode: CaseMode | None = None
    max_length: int | None = Field(default=None, ge=1)


class EmailOptionsV1(StrictContract):
    lowercase_local_part: bool = False


class PhoneOptionsV1(StrictContract):
    region: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    #: ``VALID_NUMBER`` requires an allocated numbering range;
    #: ``POSSIBLE_NUMBER`` only requires a structurally possible number for the
    #: region.  The default is omitted from serialization so existing policy
    #: checksums are unchanged.
    validation: Literal["VALID_NUMBER", "POSSIBLE_NUMBER"] = Field(
        default="VALID_NUMBER", exclude_if=lambda value: value == "VALID_NUMBER"
    )


class IdentifierOptionsV1(StrictContract):
    trim: bool = False
    case_mode: CaseMode = CaseMode.PRESERVE
    pattern: str | None = Field(default=None, max_length=256)


class TemporalOptionsV1(StrictContract):
    format_string: str = Field(min_length=1, max_length=128)
    timezone_name: str | None = Field(default=None, max_length=64)
    fold: int | None = Field(default=None, ge=0, le=1)


class NumericOptionsV1(StrictContract):
    decimal_separator: str = Field(default=".", min_length=1, max_length=1)
    grouping_separator: str | None = Field(default=None, min_length=1, max_length=1)
    scale: int | None = Field(default=None, ge=0, le=18)

    @model_validator(mode="after")
    def separators_are_distinct(self) -> "NumericOptionsV1":
        if self.grouping_separator == self.decimal_separator:
            raise ValueError("numeric separators must differ")
        return self


class MoneyOptionsV1(NumericOptionsV1):
    currency_source_path: str | None = Field(default=None, max_length=1024)
    fixed_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")


class QuantityOptionsV1(NumericOptionsV1):
    source_unit: str = Field(min_length=1, max_length=64)
    target_unit: str = Field(min_length=1, max_length=64)
    dimension: str = Field(min_length=1, max_length=64)
    multiplier: str = Field(min_length=1, max_length=64)
    offset: str = "0"
    conversion_version: str = Field(min_length=1, max_length=64)


class NullOptionsV1(StrictContract):
    unknown_sentinels: tuple[str, ...] = ()
    allow_null: bool = True


class RedactionOptionsV1(StrictContract):
    redact: bool = False


class DuplicateKeyOptionsV1(StrictContract):
    participates: bool = False
    ordinal: int = Field(default=0, ge=0)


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
    invalid_value_action: InvalidValueAction = InvalidValueAction.OBSERVE


class MappingRuleV1(StrictContract):
    rule_id: str = Field(min_length=1, max_length=128)
    rule_version: str = Field(min_length=1, max_length=64)
    source_paths: tuple[str, ...] = Field(min_length=1)
    canonical_path: str = Field(min_length=1, max_length=512)
    target_kind: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,31}$")
    enum_map: tuple[tuple[str, str], ...] = ()
    transformation_reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,127}$")
    required: bool = False
    text_options: TextOptionsV1 | None = None
    email_options: EmailOptionsV1 | None = None
    phone_options: PhoneOptionsV1 | None = None
    identifier_options: IdentifierOptionsV1 | None = None
    temporal_options: TemporalOptionsV1 | None = None
    numeric_options: NumericOptionsV1 | None = None
    money_options: MoneyOptionsV1 | None = None
    quantity_options: QuantityOptionsV1 | None = None
    null_options: NullOptionsV1 = NullOptionsV1()
    redaction_options: RedactionOptionsV1 = RedactionOptionsV1()
    duplicate_key_options: DuplicateKeyOptionsV1 = DuplicateKeyOptionsV1()
    observation_severity: Literal["INFO", "WARNING", "ERROR"] = "WARNING"
    review_required: bool = False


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
    canonical_schema_id: str = Field(default="generic-record", min_length=1, max_length=128)
    canonical_schema_version: str = Field(default="1.0", min_length=1, max_length=64)


__all__ = [
    "CaseMode",
    "DuplicateKeyOptionsV1",
    "EmailOptionsV1",
    "IdentifierOptionsV1",
    "InvalidValueAction",
    "MappingPolicyV1",
    "MappingRuleV1",
    "MoneyOptionsV1",
    "NormalizationLimitsV1",
    "NormalizationPolicyV1",
    "NullOptionsV1",
    "NumericOptionsV1",
    "PhoneOptionsV1",
    "QuantityOptionsV1",
    "RedactionOptionsV1",
    "TemporalOptionsV1",
    "TextOptionsV1",
    "UnicodeMode",
    "UnknownFieldAction",
    "WhitespaceMode",
]
