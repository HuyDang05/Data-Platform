"""Adapter compatibility decision contract."""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from .common import AdapterPinV1, StrictContract


class CompatibilityDecision(StrEnum):
    COMPATIBLE = "COMPATIBLE"
    DEPRECATED = "DEPRECATED"
    INCOMPATIBLE = "INCOMPATIBLE"


class CompatibilityDimensionName(StrEnum):
    SOURCE_TYPE = "SOURCE_TYPE"
    ADAPTER_IDENTITY = "ADAPTER_IDENTITY"
    CONFIG_SCHEMA = "CONFIG_SCHEMA"
    MANIFEST_SCHEMA = "MANIFEST_SCHEMA"
    PROTOCOL = "PROTOCOL"
    RUNTIME = "RUNTIME"
    STATUS = "STATUS"
    CAPABILITY = "CAPABILITY"


class CompatibilityDimensionV1(StrictContract):
    dimension: CompatibilityDimensionName
    compatible: bool
    reason_code: str | None = None


class AdapterCompatibilityReportV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    adapter_pin: AdapterPinV1
    decision: CompatibilityDecision
    dimensions: tuple[CompatibilityDimensionV1, ...] = Field(min_length=1)
    reason_codes: frozenset[str]
    warnings: tuple[str, ...]
