"""Validation order, failure normalization, and health projection."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .values import ObservedHealth


class ValidationStep(StrEnum):
    CONFIG_SYNTAX = "CONFIG_SYNTAX"
    SECRET_RESOLUTION = "SECRET_RESOLUTION"  # noqa: S105 - public step name
    DNS_NETWORK = "DNS_NETWORK"
    TLS_HANDSHAKE = "TLS_HANDSHAKE"
    AUTHENTICATION = "AUTHENTICATION"
    AUTHORIZATION = "AUTHORIZATION"
    PROTOCOL_CAPABILITY = "PROTOCOL_CAPABILITY"


VALIDATION_ORDER = tuple(ValidationStep)


@dataclass(frozen=True, slots=True)
class NormalizedFailure:
    code: str
    retryable: bool
    health: ObservedHealth


FAILURES = {
    "CONFIG_INVALID": NormalizedFailure("CONFIG_INVALID", False, ObservedHealth.MISCONFIGURED),
    "SECRET_NOT_FOUND": NormalizedFailure("SECRET_NOT_FOUND", False, ObservedHealth.AUTH_FAILED),
    "DNS_FAILED": NormalizedFailure("DNS_FAILED", True, ObservedHealth.UNREACHABLE),
    "NETWORK_TIMEOUT": NormalizedFailure("NETWORK_TIMEOUT", True, ObservedHealth.UNREACHABLE),
    "TLS_FAILED": NormalizedFailure("TLS_FAILED", False, ObservedHealth.TLS_FAILED),
    "AUTH_FAILED": NormalizedFailure("AUTH_FAILED", False, ObservedHealth.AUTH_FAILED),
    "PERMISSION_DENIED": NormalizedFailure(
        "PERMISSION_DENIED", False, ObservedHealth.PERMISSION_DENIED
    ),
    "RATE_LIMITED": NormalizedFailure("RATE_LIMITED", True, ObservedHealth.RATE_LIMITED),
    "CAPABILITY_MISSING": NormalizedFailure("CAPABILITY_MISSING", False, ObservedHealth.DEGRADED),
}


def normalize_failure(code: str) -> NormalizedFailure:
    return FAILURES.get(code, NormalizedFailure("PROVIDER_ERROR", False, ObservedHealth.DEGRADED))


def should_retry(failure: NormalizedFailure, *, attempt: int, max_attempts: int) -> bool:
    return failure.retryable and attempt < max_attempts


def step_outcomes(failed_step: ValidationStep | None) -> tuple[tuple[ValidationStep, str], ...]:
    failed_index = (
        len(VALIDATION_ORDER) if failed_step is None else VALIDATION_ORDER.index(failed_step)
    )
    return tuple(
        (
            step,
            "PASSED" if index < failed_index else "FAILED" if index == failed_index else "SKIPPED",
        )
        for index, step in enumerate(VALIDATION_ORDER)
    )
