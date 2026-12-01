from __future__ import annotations

from dataclasses import dataclass

from data_platform.layer4_access.m03_structured_retriever.application.ports import (
    CuratedCallOutcome,
    CuratedCallStatus,
    CuratedPortItem,
    CuratedPortRequest,
)
from data_platform.layer4_access.m03_structured_retriever.domain.capabilities import (
    CapabilityDecision,
)
from data_platform.layer4_access.m03_structured_retriever.domain.execution import (
    ExecutionContext,
    FailureBehavior,
    Necessity,
)
from data_platform.layer4_access.m03_structured_retriever.domain.hits import (
    FieldState,
    FieldValue,
    NormalizedValue,
    StructuredHit,
)
from data_platform.layer4_access.m03_structured_retriever.domain.values import (
    Classification,
    ExecutionBudget,
    FullSnapshotBinding,
    ItemIdentity,
    StructuredDirective,
    VersionRef,
)

SHA = "a" * 64


def context(
    *,
    optional: bool = False,
    query_kind: str = "GET_ENTITY",
    query_params: dict[str, object] | None = None,
) -> ExecutionContext:
    if query_params is None:
        query_params = {"entity_id": "entity"}
    return ExecutionContext(
        "req",
        "corr",
        "plan",
        "step",
        VersionRef("policy", 1, SHA),
        FullSnapshotBinding(
            "binding", "org", "scope", "CURRENT", "manifest", 1, SHA, "receipt", SHA, 1
        ),
        StructuredDirective(query_kind, query_params),
        ExecutionBudget(100, 10),
        Necessity.OPTIONAL if optional else Necessity.REQUIRED,
        FailureBehavior.EMIT_PARTIAL_WARNING if optional else FailureBehavior.FAIL_PLAN,
    )


def request(**changes: object) -> CuratedPortRequest:
    values: dict[str, object] = {
        "request_id": "req",
        "correlation_id": "corr",
        "organization_id": "org",
        "scope_key": "scope",
        "binding_ref": "binding",
        "manifest_id": "manifest",
        "manifest_version": 1,
        "manifest_checksum": SHA,
        "receipt_id": "receipt",
        "receipt_checksum": SHA,
        "projection_version": 1,
        "query_kind": "GET_ENTITY",
        "query_params": {"entity_id": "entity"},
        "limit": 10,
        "timeout_ms": 100,
    }
    values.update(changes)
    return CuratedPortRequest(**values)  # type: ignore[arg-type]


def hit() -> StructuredHit:
    return StructuredHit(
        ItemIdentity("entity", "CANONICAL_ENTITY"),
        "org",
        "scope",
        Classification.INTERNAL,
        {"name": FieldValue(FieldState.VALID, NormalizedValue("TEXT", "Alice"))},
    )


def item(**changes: object) -> CuratedPortItem:
    values: dict[str, object] = {
        "organization_id": "org",
        "scope_key": "scope",
        "manifest_id": "manifest",
        "manifest_version": 1,
        "manifest_checksum": SHA,
        "receipt_id": "receipt",
        "receipt_checksum": SHA,
        "projection_version": 1,
        "query_kind": "GET_ENTITY",
        "hit": hit(),
    }
    values.update(changes)
    return CuratedPortItem(**values)  # type: ignore[arg-type]


def outcome(
    status: CuratedCallStatus = CuratedCallStatus.OK, **changes: object
) -> CuratedCallOutcome:
    values: dict[str, object] = {
        "status": status,
        "request_id": "req",
        "correlation_id": "corr",
        "organization_id": "org",
        "scope_key": "scope",
        "items": (item(),) if status is CuratedCallStatus.OK else (),
        "safe_error_code": None
        if status in {CuratedCallStatus.OK, CuratedCallStatus.NOT_FOUND}
        else "L3-M01-FAILED",
    }
    values.update(changes)
    return CuratedCallOutcome(**values)  # type: ignore[arg-type]


SUPPORTED = CapabilityDecision(True, (), True, True, True)
BLOCKED = CapabilityDecision(False, (), False, True, True)


class FakePort:
    def __init__(self, result: CuratedCallOutcome) -> None:
        self.result = result
        self.calls: list[CuratedPortRequest] = []

    def read(self, value: CuratedPortRequest) -> CuratedCallOutcome:
        self.calls.append(value)
        return self.result


@dataclass
class FakeClock:
    values: list[int]

    def now_ms(self) -> int:
        return self.values.pop(0)


@dataclass
class FakeCancellation:
    values: list[bool]

    def cancelled(self) -> bool:
        return self.values.pop(0) if self.values else False
