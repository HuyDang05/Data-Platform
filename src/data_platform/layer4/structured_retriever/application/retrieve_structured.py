"""One-call structured retrieval orchestration with atomic response validation."""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..domain.capabilities import CapabilityDecision
from ..domain.errors import ReasonCode, RetrievalStatus
from ..domain.execution import ExecutionContext, Necessity
from ..domain.hits import StructuredHit
from ..domain.values import QueryKind
from .ports import (
    Cancellation,
    Clock,
    CuratedCallOutcome,
    CuratedCallStatus,
    CuratedPortRequest,
    CuratedReadPort,
)

MORE_RESULTS_WARNING = "L4-M03-MORE-RESULTS-AVAILABLE"


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    status: RetrievalStatus
    hits: tuple[StructuredHit, ...] = ()
    warning_code: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    port_call_count: int = 0
    page_count: int = 0
    #: The producer has more matching items after this page (initial profile: not resumable).
    more_available: bool = False


class RetrieveStructured:
    def __init__(self, port: CuratedReadPort, clock: Clock, cancellation: Cancellation) -> None:
        self._port = port
        self._clock = clock
        self._cancellation = cancellation

    def execute(
        self,
        context: ExecutionContext,
        capability: CapabilityDecision,
        request: CuratedPortRequest,
    ) -> RetrievalResult:
        coherence_error = _request_coherence_error(context, request)
        if coherence_error is not None:
            return _failure(context, RetrievalStatus.INTEGRITY_FAILURE, coherence_error, calls=0)
        if not capability.supported:
            return _failure(
                context, RetrievalStatus.FILTER_UNSUPPORTED, ReasonCode.FILTER_UNSUPPORTED, calls=0
            )
        if self._cancellation.cancelled():
            return _failure(context, RetrievalStatus.CANCELLED, ReasonCode.CANCELLED, calls=0)

        request = replace(
            request,
            limit=min(request.limit, context.budget.page_size, capability.max_limit),
            timeout_ms=min(request.timeout_ms, context.budget.deadline_ms),
        )
        start = self._clock.now_ms()
        try:
            outcome = self._port.read(request)
        except Exception:
            return _failure(context, RetrievalStatus.FAILED, ReasonCode.DEPENDENCY_FAILURE, calls=1)
        if self._cancellation.cancelled():
            return _failure(context, RetrievalStatus.CANCELLED, ReasonCode.CANCELLED, calls=1)
        if self._clock.now_ms() - start > context.budget.deadline_ms:
            return _failure(
                context, RetrievalStatus.DEADLINE_EXCEEDED, ReasonCode.DEADLINE_EXCEEDED, calls=1
            )
        integrity = _outcome_integrity_error(context, request, outcome)
        if integrity is not None:
            return _failure(context, RetrievalStatus.INTEGRITY_FAILURE, integrity, calls=1)
        if outcome.status is CuratedCallStatus.OK:
            more = outcome.next_cursor is not None
            return RetrievalResult(
                RetrievalStatus.SUCCESS,
                tuple(item.hit for item in outcome.items),
                warning_code=MORE_RESULTS_WARNING if more else None,
                port_call_count=1,
                page_count=1,
                more_available=more,
            )
        if outcome.status is CuratedCallStatus.NOT_FOUND:
            return RetrievalResult(RetrievalStatus.NO_MATCH, port_call_count=1, page_count=1)
        status, reason = _STATUS_MAP[outcome.status]
        return _failure(context, status, reason, calls=1)


_STATUS_MAP: dict[CuratedCallStatus, tuple[RetrievalStatus, ReasonCode]] = {
    CuratedCallStatus.ACCESS_DENIED: (RetrievalStatus.ACCESS_DENIED, ReasonCode.ACCESS_DENIED),
    CuratedCallStatus.FILTER_UNSUPPORTED: (
        RetrievalStatus.FILTER_UNSUPPORTED,
        ReasonCode.FILTER_UNSUPPORTED,
    ),
    CuratedCallStatus.SNAPSHOT_MISMATCH: (
        RetrievalStatus.SNAPSHOT_MISMATCH,
        ReasonCode.SNAPSHOT_MISMATCH,
    ),
    CuratedCallStatus.CURSOR_INVALID: (RetrievalStatus.CURSOR_INVALID, ReasonCode.CURSOR_INVALID),
    CuratedCallStatus.NOT_READY: (
        RetrievalStatus.DEPENDENCY_NOT_READY,
        ReasonCode.CAPABILITY_NOT_READY,
    ),
    CuratedCallStatus.FAILED: (RetrievalStatus.FAILED, ReasonCode.DEPENDENCY_FAILURE),
}


def _request_coherence_error(
    context: ExecutionContext, request: CuratedPortRequest
) -> ReasonCode | None:
    binding = context.binding
    expected = (
        (context.request_id, request.request_id),
        (context.correlation_id, request.correlation_id),
        (binding.organization_id, request.organization_id),
        (binding.scope_key, request.scope_key),
        (binding.binding_ref, request.binding_ref),
        (binding.manifest_id, request.manifest_id),
        (binding.manifest_version, request.manifest_version),
        (binding.manifest_checksum, request.manifest_checksum),
        (binding.receipt_id, request.receipt_id),
        (binding.receipt_checksum, request.receipt_checksum),
        (binding.projection_version, request.projection_version),
        (QueryKind(context.directive.query_kind).value, request.query_kind),
    )
    return ReasonCode.INVALID_CONTEXT if any(left != right for left, right in expected) else None


def _outcome_integrity_error(
    context: ExecutionContext, request: CuratedPortRequest, outcome: CuratedCallOutcome
) -> ReasonCode | None:
    # A producer cursor only means "more items exist" after a full, valid page; it is never
    # forwarded (the initial profile is single-page) and never accompanies an empty answer.
    if len(outcome.items) > request.limit:
        return ReasonCode.RESPONSE_INTEGRITY
    if outcome.next_cursor is not None and outcome.status is not CuratedCallStatus.OK:
        return ReasonCode.RESPONSE_INTEGRITY
    if (
        outcome.request_id != request.request_id
        or outcome.correlation_id != request.correlation_id
        or outcome.organization_id != request.organization_id
        or outcome.scope_key != request.scope_key
    ):
        return ReasonCode.RESPONSE_INTEGRITY
    if outcome.status is CuratedCallStatus.OK:
        if not outcome.items or outcome.safe_error_code is not None:
            return ReasonCode.RESPONSE_INTEGRITY
    elif outcome.status is CuratedCallStatus.NOT_FOUND:
        if outcome.items or outcome.safe_error_code is not None:
            return ReasonCode.RESPONSE_INTEGRITY
    elif outcome.items or outcome.safe_error_code is None:
        return ReasonCode.RESPONSE_INTEGRITY
    binding = context.binding
    for item in outcome.items:
        if (
            item.organization_id != request.organization_id
            or item.scope_key != request.scope_key
            or item.manifest_id != binding.manifest_id
            or item.manifest_version != binding.manifest_version
            or item.manifest_checksum != binding.manifest_checksum
            or item.receipt_id != binding.receipt_id
            or item.receipt_checksum != binding.receipt_checksum
            or item.projection_version != binding.projection_version
            or item.query_kind != request.query_kind
            or item.hit.organization_id != request.organization_id
            or item.hit.scope_key != request.scope_key
        ):
            return ReasonCode.RESPONSE_INTEGRITY
    return None


def _failure(
    context: ExecutionContext,
    status: RetrievalStatus,
    reason: ReasonCode,
    *,
    calls: int,
) -> RetrievalResult:
    code = reason.value.replace("_", "-")
    if context.necessity is Necessity.OPTIONAL:
        return RetrievalResult(
            status,
            warning_code=code,
            port_call_count=calls,
            page_count=calls,
        )
    return RetrievalResult(
        status,
        error_code=code,
        error_message="structured retrieval could not be completed",
        port_call_count=calls,
        page_count=calls,
    )


__all__ = ["MORE_RESULTS_WARNING", "RetrievalResult", "RetrieveStructured"]
