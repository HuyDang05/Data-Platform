"""Stable normalized adapter error contract."""

from enum import StrEnum
from typing import Literal

from pydantic import Field

from .common import StrictContract


class ErrorCategory(StrEnum):
    CONFIG = "CONFIG"
    DNS = "DNS"
    NETWORK = "NETWORK"
    TIMEOUT = "TIMEOUT"
    TLS = "TLS"
    AUTHENTICATION = "AUTHENTICATION"
    AUTHORIZATION = "AUTHORIZATION"
    RATE_LIMIT = "RATE_LIMIT"
    PROTOCOL = "PROTOCOL"
    UNSUPPORTED = "UNSUPPORTED"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"
    INTERNAL = "INTERNAL"
    CANCELLED = "CANCELLED"


class NormalizedAdapterErrorV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    code: str = Field(pattern=r"^L1-[A-Z0-9-]+$")
    category: ErrorCategory
    retryable: bool
    message: str = Field(min_length=1)
    operation: str = Field(min_length=1)
    attempt: int = Field(ge=1)
    cause_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    provider_status: str | int | None = None
