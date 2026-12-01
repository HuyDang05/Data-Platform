"""Disabled-by-default composition for the stateless M03 use case.

Store read roles are never hard-coded: the composition receives a server-derived
``StoreAccessGrant`` (reviewed role mapping of the M08 policy file) per call. Without one the
curated store is not called at all.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from typing import Any, cast

from .application.ports import (
    Cancellation,
    Clock,
    CuratedPortRequest,
    CuratedReadPort,
    StoreAccessGrant,
)
from .application.retrieve_structured import RetrievalResult, RetrieveStructured
from .domain.capabilities import (
    CapabilityDecision,
    CapabilityState,
    FilterDimension,
    FilterProof,
)
from .domain.errors import RetrievalStatus
from .infrastructure.m02_step import to_execution_context
from .infrastructure.m08_context import to_port_authorization
from .public.v1.common import SafeErrorV1
from .public.v1.retrieval import (
    ResultStatus,
    StructuredEvidenceHitV1,
    StructuredExecutionRequestV1,
    StructuredRetrievalResultV1,
)

_PUBLIC_STATUS: dict[RetrievalStatus, ResultStatus] = {
    RetrievalStatus.SUCCESS: "SUCCEEDED",
    RetrievalStatus.NO_MATCH: "NO_MATCH_IN_AUTHORIZED_SNAPSHOT",
    RetrievalStatus.ACCESS_DENIED: "ACCESS_DENIED",
    RetrievalStatus.FILTER_UNSUPPORTED: "POLICY_FILTER_UNSUPPORTED",
    RetrievalStatus.SNAPSHOT_MISMATCH: "SNAPSHOT_MISMATCH",
    RetrievalStatus.CURSOR_INVALID: "CURSOR_INVALID",
    RetrievalStatus.DEPENDENCY_NOT_READY: "DEPENDENCY_NOT_READY",
    RetrievalStatus.FAILED: "DEPENDENCY_FAILED",
    RetrievalStatus.INTEGRITY_FAILURE: "INTEGRITY_MISMATCH",
    RetrievalStatus.BUDGET_EXCEEDED: "BUDGET_EXHAUSTED",
    RetrievalStatus.DEADLINE_EXCEEDED: "DEADLINE_EXCEEDED",
    RetrievalStatus.CANCELLED: "DEADLINE_EXCEEDED",
}
_RETRYABLE = frozenset(
    {
        RetrievalStatus.SNAPSHOT_MISMATCH,
        RetrievalStatus.DEPENDENCY_NOT_READY,
        RetrievalStatus.FAILED,
        RetrievalStatus.DEADLINE_EXCEEDED,
    }
)


class SystemClock:
    def now_ms(self) -> int:
        return time.monotonic_ns() // 1_000_000


class NeverCancelled:
    def cancelled(self) -> bool:
        return False


@dataclass(frozen=True, slots=True)
class StructuredRetrieverFacade:
    port: CuratedReadPort
    clock: Clock
    cancellation: Cancellation
    producer_contracts_accepted: bool = False

    def retrieve(
        self,
        request: StructuredExecutionRequestV1,
        *,
        store_access: StoreAccessGrant | None = None,
    ) -> RetrievalResult:
        if not self.producer_contracts_accepted:
            return RetrievalResult(
                RetrievalStatus.DEPENDENCY_NOT_READY,
                error_code="L4-M03-CAPABILITY-NOT-READY",
                error_message="structured retrieval producer contracts are not accepted",
            )
        if store_access is None:
            return RetrievalResult(
                RetrievalStatus.ACCESS_DENIED,
                error_code="L4-M03-STORE-ACCESS-NOT-GRANTED",
                error_message="no curated-store access is granted to this principal",
            )
        context = to_execution_context(request)
        proofs = tuple(
            FilterProof(
                FilterDimension(item.dimension),
                CapabilityState(item.status),
                item.enforcement_stage,
            )
            for item in request.capability.filter_proofs
        )
        capability = CapabilityDecision.evaluate(
            mandatory=tuple(
                FilterDimension(item) for item in request.authorization.mandatory_filter_dimensions
            ),
            proofs=proofs,
            query_kind=request.structured_query.query_kind,
            query_families=request.capability.query_families,
            selector_mode=request.binding.selector_mode,
            selector_modes=request.capability.selector_modes,
        )
        scopes = tuple(request.authorization.permitted_scope_keys)
        authority = to_port_authorization(
            request.authorization,
            roles=store_access.roles,
            # L3-M01 reveals CONFIDENTIAL/RESTRICTED values only under its ``pii`` data scope.
            data_scopes=(*scopes, "pii") if store_access.pii else scopes,
            obligation_mapping={code: code for code in request.authorization.obligation_codes},
        )
        authority = replace(authority, purpose_code=store_access.purpose_code)
        binding = request.binding
        port_request = CuratedPortRequest(
            request.request_id,
            request.correlation_id,
            binding.organization_id,
            binding.scope_key,
            binding.binding_ref,
            binding.manifest_id,
            binding.manifest_version,
            binding.manifest_checksum,
            binding.receipt_id,
            binding.receipt_checksum,
            binding.projection_version,
            request.structured_query.query_kind,
            request.structured_query.model_dump(exclude={"query_kind"}),
            request.budget.page_size,
            request.budget.remaining_deadline_ms,
            authorization=authority,
            selector_mode=binding.selector_mode,
            historical_access_reason=binding.historical_access_reason,
        )
        return RetrieveStructured(self.port, self.clock, self.cancellation).execute(
            context, capability, port_request
        )

    def execute(
        self,
        request: StructuredExecutionRequestV1,
        *,
        store_access: StoreAccessGrant | None = None,
    ) -> StructuredRetrievalResultV1:
        """Run the step and return the public ``structured-result.v1`` contract."""
        return to_public_result(request, self.retrieve(request, store_access=store_access))


def to_public_result(
    request: StructuredExecutionRequestV1, result: RetrievalResult
) -> StructuredRetrievalResultV1:
    status = _PUBLIC_STATUS[result.status]
    calls = min(result.port_call_count, 1)
    pages = min(result.page_count, calls)
    hits: tuple[StructuredEvidenceHitV1, ...] = ()
    error: SafeErrorV1 | None = None
    if status == "SUCCEEDED":
        public = [hit.public for hit in result.hits]
        if not public or any(not isinstance(item, StructuredEvidenceHitV1) for item in public):
            status, calls = "INTEGRITY_MISMATCH", 1
            error = SafeErrorV1(
                code="L4-M03-RESPONSE-INTEGRITY",
                retryable=False,
                safe_message="structured hits could not be projected losslessly",
            )
        else:
            hits = cast(tuple[StructuredEvidenceHitV1, ...], tuple(public))
    elif status != "NO_MATCH_IN_AUTHORIZED_SNAPSHOT":
        code = result.error_code or result.warning_code or "L4-M03-DEPENDENCY-FAILURE"
        error = SafeErrorV1(
            code=code if code.startswith("L4-M03-") else "L4-M03-DEPENDENCY-FAILURE",
            retryable=result.status in _RETRYABLE,
            safe_message=result.error_message or "structured retrieval could not be completed",
        )
    if status in {"SUCCEEDED", "NO_MATCH_IN_AUTHORIZED_SNAPSHOT"} and calls != 1:
        # Contract: answered statuses always come from exactly one completed store call.
        status, error = (
            "INTEGRITY_MISMATCH",
            SafeErrorV1(
                code="L4-M03-RESPONSE-INTEGRITY",
                retryable=False,
                safe_message="structured result counters are incoherent",
            ),
        )
        hits = ()
    warning = result.warning_code if status == "SUCCEEDED" else None
    payload: dict[str, Any] = {
        "request_id": request.request_id,
        "correlation_id": request.correlation_id,
        "plan_id": request.plan_id,
        "step_id": request.step.step_id,
        "binding_ref": request.binding.binding_ref,
        "status": status,
        "hits": hits,
        "warning_code": warning,
        "error": error,
        "port_call_count": calls,
        "page_count": pages,
    }
    return StructuredRetrievalResultV1(**payload)


def build_structured_retriever(
    port: CuratedReadPort,
    *,
    m02_contract_accepted: bool = False,
    m08_contract_accepted: bool = False,
    l3_contract_accepted: bool = False,
    clock: Clock | None = None,
    cancellation: Cancellation | None = None,
) -> StructuredRetrieverFacade:
    return StructuredRetrieverFacade(
        port,
        clock or SystemClock(),
        cancellation or NeverCancelled(),
        m02_contract_accepted and m08_contract_accepted and l3_contract_accepted,
    )


__all__ = [
    "StoreAccessGrant",
    "StructuredRetrieverFacade",
    "build_structured_retriever",
    "to_public_result",
]
