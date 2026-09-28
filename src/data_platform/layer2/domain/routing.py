"""Deterministic P1 intake routing. F008 does not execute extractors."""

from __future__ import annotations

from typing import Protocol

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode

STRUCTURED_EXTRACTION = "STRUCTURED_EXTRACTION"


class RouteablePlan(Protocol):
    source_type: str
    asset_type: str
    recommended_processors: tuple[str, ...]


class RoutePolicy(Protocol):
    @property
    def allowed_source_types(self) -> tuple[str, ...]: ...

    @property
    def allowed_asset_types(self) -> tuple[str, ...]: ...

    @property
    def allowed_processors(self) -> tuple[str, ...]: ...


def route_intake(plan: RouteablePlan, policy: RoutePolicy) -> str:
    if plan.source_type not in policy.allowed_source_types:
        raise Layer2Error(
            Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
            "Source type is not allowed for F008 intake",
        )
    if plan.asset_type not in policy.allowed_asset_types:
        raise Layer2Error(
            Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
            "Asset type is not allowed for F008 intake",
        )
    processors = tuple(plan.recommended_processors)
    if STRUCTURED_EXTRACTION not in processors:
        raise Layer2Error(
            Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
            "ProcessingPlan does not recommend STRUCTURED_EXTRACTION",
        )
    if not any(item in policy.allowed_processors for item in processors):
        raise Layer2Error(
            Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
            "No allowed processor is present on the plan",
        )
    return STRUCTURED_EXTRACTION
