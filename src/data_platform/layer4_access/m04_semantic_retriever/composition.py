"""Disabled-by-default composition for the stateless L4-M04 use case."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, Protocol, cast

from .application.ports import (
    Cancellation,
    Clock,
    QueryPreparationPort,
    SafeTelemetry,
    VectorSearchPort,
)
from .application.retrieve_semantic import RetrieveSemantic
from .domain.errors import ReasonCode, RetrievalStatus
from .domain.execution import BranchOutcome, RetrievalResult
from .domain.values import Modality
from .infrastructure.m02_plan import to_execution_context
from .public.v1.common import SafeErrorV1
from .public.v1.retrieval import (
    BranchOutcomeV1,
    EvidencePointerV1,
    FusionProofV1,
    HydratedContentV1,
    SemanticCandidateV1,
    SemanticExecutionRequestV1,
    SemanticRetrievalResultV1,
)


class SystemClock:
    def now_ms(self) -> int:
        return time.monotonic_ns() // 1_000_000


class NeverCancelled:
    def cancelled(self) -> bool:
        return False


@dataclass(slots=True)
class NullTelemetry:
    events: list[dict[str, str | int | bool]] = field(default_factory=list)

    def record(self, values: Mapping[str, str | int | bool]) -> None:
        self.events.append(dict(values))


class ChunkContentPort(Protocol):
    """Owner hydration of final candidates (masked source spans), keyed by chunk id/version."""

    def hydrate(
        self,
        request: SemanticExecutionRequestV1,
        candidates: tuple[SemanticCandidateV1, ...],
    ) -> dict[tuple[str, int], HydratedContentV1]: ...


@dataclass(frozen=True, slots=True)
class SemanticRetrieverFacade:
    preparation_ports: Mapping[Modality, QueryPreparationPort]
    search_port: VectorSearchPort
    clock: Clock
    cancellation: Cancellation
    telemetry: SafeTelemetry
    base_contracts_accepted: bool = False
    lexical_preparation_accepted: bool = False
    dense_preparation_accepted: bool = False
    content_port: ChunkContentPort | None = None

    def retrieve(self, request: SemanticExecutionRequestV1) -> SemanticRetrievalResultV1:
        result = self._retrieve(request)
        if self.content_port is None or result.status != "SUCCEEDED":
            return result
        try:
            hydrated = self.content_port.hydrate(request, result.candidates)
        except Exception:  # hydration is additive: the pointer-only answer stays valid
            self.telemetry.record({"hydration": "UNAVAILABLE"})
            return result
        if not hydrated:
            return result
        candidates = [
            {
                **item.model_dump(),
                "hydration_status": "HYDRATED",
                "content": hydrated[(item.chunk_id, item.chunk_version)].model_dump(),
            }
            if (item.chunk_id, item.chunk_version) in hydrated
            else item.model_dump()
            for item in result.candidates
        ]
        # Re-validate: content must stay bound to each candidate's own citation map.
        return SemanticRetrievalResultV1.model_validate(
            {**result.model_dump(), "candidates": candidates}
        )

    def _retrieve(self, request: SemanticExecutionRequestV1) -> SemanticRetrievalResultV1:
        required = {item.modality for item in request.branches}
        preparation_ready = ("LEXICAL" not in required or self.lexical_preparation_accepted) and (
            "DENSE" not in required or self.dense_preparation_accepted
        )
        if not self.base_contracts_accepted or not preparation_ready:
            domain_result = RetrievalResult(
                RetrievalStatus.NOT_READY,
                branch_outcomes=tuple(_disabled_branch(item.modality) for item in request.branches),
                error_code=ReasonCode.PREPARATION_NOT_READY,
                error_message="semantic retrieval producer contracts are not accepted",
            )
            return _public_result(request, domain_result)
        context, capabilities = to_execution_context(request)
        result = RetrieveSemantic(
            self.preparation_ports,
            self.search_port,
            self.clock,
            self.cancellation,
            self.telemetry,
        ).execute(context, capabilities)
        return _public_result(request, result)


def build_semantic_retriever(
    preparation_ports: Mapping[Modality, QueryPreparationPort],
    search_port: VectorSearchPort,
    *,
    m02_contract_accepted: bool = False,
    m08_contract_accepted: bool = False,
    lexical_preparation_accepted: bool = False,
    dense_preparation_accepted: bool = False,
    l3_m02_contract_accepted: bool = False,
    l3_m04_binding_accepted: bool = False,
    clock: Clock | None = None,
    cancellation: Cancellation | None = None,
    telemetry: SafeTelemetry | None = None,
    content_port: ChunkContentPort | None = None,
) -> SemanticRetrieverFacade:
    base_accepted = all(
        (
            m02_contract_accepted,
            m08_contract_accepted,
            l3_m02_contract_accepted,
            l3_m04_binding_accepted,
        )
    )
    return SemanticRetrieverFacade(
        dict(preparation_ports),
        search_port,
        clock or SystemClock(),
        cancellation or NeverCancelled(),
        telemetry or NullTelemetry(),
        base_accepted,
        lexical_preparation_accepted,
        dense_preparation_accepted,
        content_port,
    )


def _disabled_branch(modality: str) -> BranchOutcome:
    return BranchOutcome(
        cast("Literal['LEXICAL', 'DENSE']", modality),
        "NOT_READY",
        0,
        0,
        safe_code=ReasonCode.PREPARATION_NOT_READY.value,
    )


def _public_result(
    request: SemanticExecutionRequestV1, result: RetrievalResult
) -> SemanticRetrievalResultV1:
    candidates = tuple(
        SemanticCandidateV1(
            organization_id=item.identity.organization_id,
            scope_key=item.identity.scope_key,
            manifest_id=item.identity.manifest_id,
            manifest_version=item.identity.manifest_version,
            manifest_checksum=item.metadata.manifest_checksum,
            profile_root=item.identity.profile_root,
            chunk_id=item.identity.chunk_id,
            chunk_version=item.identity.chunk_version,
            artifact_id=item.metadata.artifact_id,
            artifact_version=item.metadata.artifact_version,
            artifact_checksum=item.metadata.artifact_checksum,
            membership_state=item.metadata.membership_state,
            classification=item.metadata.classification.value,
            asset_id=item.metadata.asset_id,
            document_id=item.metadata.document_id,
            document_type=item.metadata.document_type,
            citation=EvidencePointerV1(
                citation_map_id=item.metadata.citation.citation_map_id,
                citation_map_version=item.metadata.citation.citation_map_version,
                citation_checksum=item.metadata.citation.citation_checksum,
                evidence_reference_ids=item.metadata.citation.evidence_reference_ids,
            ),
            lexical_rank=item.lexical_rank,
            lexical_score=item.lexical_score,
            lexical_search_path=(
                item.lexical_search_path.value if item.lexical_search_path is not None else None
            ),
            dense_rank=item.dense_rank,
            dense_score=item.dense_score,
            dense_search_path=(
                item.dense_search_path.value if item.dense_search_path is not None else None
            ),
            fused_rank=item.fused_rank,
            fused_score=item.fused_score,
            fusion_owner=item.fusion_owner,
        )
        for item in result.candidates
    )
    outcomes = tuple(
        BranchOutcomeV1(
            modality=item.modality,
            status=item.status,
            attempt_count=item.attempt_count,
            search_call_count=item.search_call_count,
            search_path=item.search_path,
            safe_code=item.safe_code,
        )
        for item in result.branch_outcomes
    )
    error = None
    if result.error_code is not None:
        error = SafeErrorV1(
            code=result.error_code.value,
            retryable=result.error_code is ReasonCode.DEPENDENCY_FAILURE,
            safe_message=result.error_message or "semantic retrieval could not be completed",
        )
    binding = request.binding
    return SemanticRetrievalResultV1(
        request_id=request.request_id,
        correlation_id=request.correlation_id,
        organization_id=request.organization_id,
        plan_id=request.plan_id,
        status=result.status.value,
        requested_mode=request.selected_mode,
        executed_mode=request.selected_mode,
        policy_checksum=request.authorization.policy.checksum,
        binding_ref=binding.binding_ref,
        profile_roots=tuple(item.profile_root for item in request.branches),
        candidates=candidates,
        branch_outcomes=outcomes,
        fusion=FusionProofV1() if result.fusion_applied else None,
        search_call_count=result.search_call_count,
        warning_codes=result.warning_codes,
        error=error,
    )


__all__ = ["ChunkContentPort", "SemanticRetrieverFacade", "build_semantic_retriever"]
