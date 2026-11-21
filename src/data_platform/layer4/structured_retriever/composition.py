"""Disabled-by-default composition for the stateless M03 use case."""

from __future__ import annotations

import time
from dataclasses import dataclass

from .adapters.m02_step import to_execution_context
from .adapters.m08_context import to_port_authorization
from .application.ports import Cancellation, Clock, CuratedPortRequest, CuratedReadPort
from .application.retrieve_structured import RetrievalResult, RetrieveStructured
from .domain.capabilities import (
    CapabilityDecision,
    CapabilityState,
    FilterDimension,
    FilterProof,
)
from .domain.errors import RetrievalStatus
from .public.v1.retrieval import StructuredExecutionRequestV1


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

    def retrieve(self, request: StructuredExecutionRequestV1) -> RetrievalResult:
        if not self.producer_contracts_accepted:
            return RetrievalResult(
                RetrievalStatus.DEPENDENCY_NOT_READY,
                error_code="L4-M03-CAPABILITY-NOT-READY",
                error_message="structured retrieval producer contracts are not accepted",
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
        authority = to_port_authorization(
            request.authorization,
            roles=("structured-reader",),
            data_scopes=request.authorization.permitted_scope_keys,
            obligation_mapping={code: code for code in request.authorization.obligation_codes},
        )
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
        )
        return RetrieveStructured(self.port, self.clock, self.cancellation).execute(
            context, capability, port_request
        )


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


__all__ = ["StructuredRetrieverFacade", "build_structured_retriever"]
