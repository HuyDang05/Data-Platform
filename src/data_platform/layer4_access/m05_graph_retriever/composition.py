"""Disabled-by-default composition for the DRAFT L4-M05 capability."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import cast

from .application import (
    Cancellation,
    Clock,
    GraphExecution,
    GraphReadProtocol,
    RetrieveGraph,
    TelemetrySink,
)
from .domain.bindings import SnapshotBinding
from .domain.capabilities import GraphCapability
from .domain.errors import ReasonCode
from .domain.execution import ResultStatus, RetrievalResult
from .domain.values import ExecutionBudget, SelectorMode, VersionRef
from .infrastructure.m02_plan import graph_directive_from_mapping
from .infrastructure.m08_context import authorization_from_public, proofs_from_public
from .public.v1 import (
    CurrentGraphBindingV1,
    GraphBranchOutcomeV1,
    GraphEdgeCandidateV1,
    GraphEvidenceCandidateV1,
    GraphExecutionRequestV1,
    GraphNodeCandidateV1,
    GraphRetrievalResultV1,
    SafeErrorV1,
)


class _Clock:
    def monotonic_ms(self) -> int:
        return time.monotonic_ns() // 1_000_000


class _Cancellation:
    def cancelled(self) -> bool:
        return False


class _Telemetry:
    def record(self, event: str, fields: dict[str, int | str | bool]) -> None:
        del event, fields


@dataclass(frozen=True, slots=True)
class GraphRetrieverFacade:
    port: GraphReadProtocol | None = None
    accepted_m02_directive: bool = False
    accepted_m08_filter_contract: bool = False
    accepted_l3_graph_contract: bool = False
    clock: Clock = field(default_factory=_Clock)
    cancellation: Cancellation = field(default_factory=_Cancellation)
    telemetry: TelemetrySink = field(default_factory=_Telemetry)

    @property
    def available(self) -> bool:
        return bool(
            self.port is not None
            and self.accepted_m02_directive
            and self.accepted_m08_filter_contract
            and self.accepted_l3_graph_contract
        )

    def retrieve(self, request: GraphExecutionRequestV1) -> GraphRetrievalResultV1:
        if not self.available:
            return _public_result(
                request,
                RetrievalResult(
                    ResultStatus.NOT_READY,
                    "NOT_CALLED",
                    error_code=ReasonCode.CAPABILITY_NOT_READY,
                    error_message="graph retrieval capability is not ready",
                ),
            )
        port = cast(GraphReadProtocol, self.port)
        binding = request.binding
        snapshot = SnapshotBinding(
            SelectorMode(binding.mode),
            binding.binding_ref,
            binding.organization_id,
            binding.scope_key,
            binding.manifest_id,
            binding.manifest_version,
            binding.manifest_checksum,
            receipt_id=binding.receipt_id if isinstance(binding, CurrentGraphBindingV1) else None,
            receipt_checksum=(
                binding.receipt_checksum if isinstance(binding, CurrentGraphBindingV1) else None
            ),
            head_token=binding.head_token if isinstance(binding, CurrentGraphBindingV1) else None,
            graph_projection_version=(
                binding.graph_projection_version
                if isinstance(binding, CurrentGraphBindingV1)
                else None
            ),
            attestation=(
                VersionRef(
                    binding.attestation.id,
                    binding.attestation.version,
                    binding.attestation.checksum,
                )
                if isinstance(binding, CurrentGraphBindingV1)
                else None
            ),
            historical_access_reason=(
                binding.historical_access_reason
                if not isinstance(binding, CurrentGraphBindingV1)
                else None
            ),
            history_permission=(
                VersionRef(
                    binding.history_permission.id,
                    binding.history_permission.version,
                    binding.history_permission.checksum,
                )
                if not isinstance(binding, CurrentGraphBindingV1)
                else None
            ),
        )
        capability = request.capability
        execution = GraphExecution(
            request.request_id,
            request.correlation_id,
            request.organization_id,
            authorization_from_public(request.authorization),
            snapshot,
            graph_directive_from_mapping(
                request.directive.model_dump(),
                accepted_producer_contract=self.accepted_m02_directive,
            ),
            proofs_from_public(request.filter_proofs),
            GraphCapability(
                VersionRef(
                    capability.producer.id,
                    capability.producer.version,
                    capability.producer.checksum,
                ),
                capability.state,
                capability.binding_proof,
                capability.edge_evidence,
                capability.cursor_profile,
            ),
            ExecutionBudget(**request.budget.model_dump()),
        )
        service = RetrieveGraph(
            port,
            self.clock,
            self.cancellation,
            self.telemetry,
        )
        return _public_result(request, service.execute(execution))


def _public_result(
    request: GraphExecutionRequestV1, result: RetrievalResult
) -> GraphRetrievalResultV1:
    candidates = tuple(
        GraphEvidenceCandidateV1(
            candidate_id=candidate.candidate_id,
            nodes=tuple(
                GraphNodeCandidateV1(
                    stable_id=node.stable_id,
                    entity_type=node.entity_type.value,
                    snapshot_checksum=node.snapshot_checksum,
                    artifact_id=node.artifact_id,
                    artifact_version=node.artifact_version,
                    artifact_checksum=node.artifact_checksum,
                    membership_state=node.membership_state.value,
                    evidence_reference_ids=node.evidence_reference_ids,
                )
                for node in candidate.nodes
            ),
            edges=tuple(
                GraphEdgeCandidateV1(
                    relation_id=item.edge.relation_id,
                    relation_type=item.edge.relation_type.value,
                    relation_version=item.edge.relation_version,
                    relation_checksum=item.edge.relation_checksum,
                    source_stable_id=item.edge.source_stable_id,
                    source_type=item.edge.source_type.value,
                    target_stable_id=item.edge.target_stable_id,
                    target_type=item.edge.target_type.value,
                    membership_state=item.edge.membership_state.value,
                    traversal_orientation=item.traversal_orientation.value,
                    evidence_reference_ids=item.edge.evidence_reference_ids,
                )
                for item in candidate.edges
            ),
            evidence_completeness=candidate.evidence_completeness.value,
        )
        for candidate in result.candidates
    )
    error = (
        SafeErrorV1(
            code=result.error_code.value,
            retryable=result.error_code is ReasonCode.DEPENDENCY_UNAVAILABLE,
            safe_message=result.error_message or "graph retrieval could not be completed",
        )
        if result.error_code is not None
        else None
    )
    return GraphRetrievalResultV1(
        contract="data-platform.l4.m05.graph-result.v1",
        schema_version="1.0",
        request_id=request.request_id,
        correlation_id=request.correlation_id,
        organization_id=request.organization_id,
        plan_id=request.plan_id,
        step_id=request.step.step_id,
        status=result.status.value,
        query_family=request.directive.query_family,
        policy_checksum=request.authorization.policy.checksum,
        binding_ref=request.binding.binding_ref,
        candidates=candidates,
        outcome=GraphBranchOutcomeV1(
            producer_status=result.producer_status,
            attempt_count=result.attempt_count,
            graph_call_count=result.graph_call_count,
            safe_code=result.error_code.value if result.error_code is not None else None,
        ),
        graph_call_count=result.graph_call_count,
        next_cursor=result.next_cursor,
        warning_codes=result.warning_codes,
        error=error,
    )


def build_graph_retriever(
    *,
    port: GraphReadProtocol | None = None,
    accepted_m02_directive: bool = False,
    accepted_m08_filter_contract: bool = False,
    accepted_l3_graph_contract: bool = False,
    clock: Clock | None = None,
    cancellation: Cancellation | None = None,
    telemetry: TelemetrySink | None = None,
) -> GraphRetrieverFacade:
    return GraphRetrieverFacade(
        port,
        accepted_m02_directive,
        accepted_m08_filter_contract,
        accepted_l3_graph_contract,
        clock or _Clock(),
        cancellation or _Cancellation(),
        telemetry or _Telemetry(),
    )


__all__ = ["GraphRetrieverFacade", "build_graph_retriever"]
