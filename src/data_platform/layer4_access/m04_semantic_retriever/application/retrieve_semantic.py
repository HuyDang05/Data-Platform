"""Bounded post-authorization semantic retrieval use case."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from ..domain.bindings import FilterCapabilityDecision
from ..domain.candidates import ModalityCandidate, SemanticCandidate, validate_ranked_list
from ..domain.errors import (
    DependencyError,
    ReasonCode,
    RetrievalStatus,
    Retryability,
    SemanticRetrieverError,
)
from ..domain.execution import BranchOutcome, ExecutionContext, RetrievalResult
from ..domain.fusion import reciprocal_rank_fuse
from ..domain.values import Modality, SemanticMode
from .ports import (
    Cancellation,
    Clock,
    PreparationCapability,
    PreparedDenseQuery,
    PreparedLexicalQuery,
    QueryPreparationPort,
    SafeTelemetry,
    SearchStatus,
    VectorSearchOutcome,
    VectorSearchPort,
    VectorSearchRequest,
)


class RetrieveSemantic:
    def __init__(
        self,
        preparation_ports: Mapping[Modality, QueryPreparationPort],
        search_port: VectorSearchPort,
        clock: Clock,
        cancellation: Cancellation,
        telemetry: SafeTelemetry,
    ) -> None:
        self._preparation_ports = dict(preparation_ports)
        self._search_port = search_port
        self._clock = clock
        self._cancellation = cancellation
        self._telemetry = telemetry

    def execute(
        self,
        context: ExecutionContext,
        capabilities: Mapping[Modality, PreparationCapability],
    ) -> RetrievalResult:
        filter_decision = FilterCapabilityDecision.evaluate(context.filter_proofs)
        if not filter_decision.supported:
            return self._failure(
                context,
                RetrievalStatus.POLICY_FILTER_UNSUPPORTED,
                ReasonCode.POLICY_FILTER_UNSUPPORTED,
                _zero_call_outcomes(context, ReasonCode.POLICY_FILTER_UNSUPPORTED),
            )
        if self._cancellation.cancelled():
            return self._failure(
                context,
                RetrievalStatus.CANCELLED,
                ReasonCode.CANCELLED,
                _zero_call_outcomes(context, ReasonCode.CANCELLED),
            )
        started = self._clock.now_ms()
        modality_lists: dict[Modality, tuple[ModalityCandidate, ...]] = {}
        outcomes: list[BranchOutcome] = []
        calls = 0
        for branch in context.branches:
            modality = branch.modality
            capability = capabilities.get(modality)
            port = self._preparation_ports.get(modality)
            if capability is None or port is None or capability.state != "AVAILABLE":
                outcome = BranchOutcome(
                    modality.value,
                    "NOT_READY",
                    0,
                    0,
                    safe_code=ReasonCode.PREPARATION_NOT_READY.value,
                )
                return self._failure(
                    context,
                    RetrievalStatus.NOT_READY,
                    ReasonCode.PREPARATION_NOT_READY,
                    (*outcomes, outcome),
                    calls,
                )
            if capability.profile_root != branch.profile_root:
                outcome = BranchOutcome(
                    modality.value,
                    "PROFILE_MISMATCH",
                    0,
                    0,
                    safe_code=ReasonCode.PROFILE_MISMATCH.value,
                )
                return self._failure(
                    context,
                    RetrievalStatus.PROFILE_MISMATCH,
                    ReasonCode.PROFILE_MISMATCH,
                    (*outcomes, outcome),
                    calls,
                )
            branch_result = self._execute_branch(context, modality, capability, port, started)
            calls += branch_result[2]
            outcomes.append(branch_result[1])
            if isinstance(branch_result[0], RetrievalResult):
                failure = branch_result[0]
                return RetrievalResult(
                    failure.status,
                    branch_outcomes=tuple(outcomes),
                    search_call_count=calls,
                    warning_codes=failure.warning_codes,
                    error_code=failure.error_code,
                    error_message=failure.error_message,
                )
            modality_lists[modality] = branch_result[0].candidates

        lexical = modality_lists.get(Modality.LEXICAL, ())
        dense = modality_lists.get(Modality.DENSE, ())
        if not lexical and not dense:
            return RetrievalResult(
                RetrievalStatus.NO_MATCH,
                branch_outcomes=tuple(outcomes),
                search_call_count=calls,
                warning_codes=context.planner_warning_codes,
            )
        try:
            if context.selected_mode is SemanticMode.HYBRID:
                candidates = reciprocal_rank_fuse(lexical, dense, top_k=context.budget.top_k)
                fusion_applied = True
            else:
                values = lexical or dense
                candidates = tuple(
                    SemanticCandidate.from_modality(item) for item in values[: context.budget.top_k]
                )
                fusion_applied = False
        except ValueError:
            return self._failure(
                context,
                RetrievalStatus.INTEGRITY_MISMATCH,
                ReasonCode.RESPONSE_INTEGRITY,
                tuple(outcomes),
                calls,
            )
        self._telemetry.record(
            {
                "status": RetrievalStatus.SUCCEEDED.value,
                "mode": context.selected_mode.value,
                "search_call_count": calls,
                "candidate_count": len(candidates),
            }
        )
        return RetrievalResult(
            RetrievalStatus.SUCCEEDED,
            candidates,
            tuple(outcomes),
            calls,
            context.planner_warning_codes,
            fusion_applied=fusion_applied,
        )

    def _execute_branch(
        self,
        context: ExecutionContext,
        modality: Modality,
        capability: PreparationCapability,
        port: QueryPreparationPort,
        started: int,
    ) -> tuple[VectorSearchOutcome | RetrievalResult, BranchOutcome, int]:
        attempts = 0
        calls = 0
        max_attempts = context.budget.max_transient_retries + 1
        while attempts < max_attempts:
            if self._cancellation.cancelled():
                failure = self._failure(
                    context, RetrievalStatus.CANCELLED, ReasonCode.CANCELLED, (), calls
                )
                return failure, BranchOutcome(modality.value, "FAILED", attempts, calls), calls
            if self._clock.now_ms() - started >= context.budget.deadline_ms:
                failure = self._failure(
                    context,
                    RetrievalStatus.DEADLINE_EXCEEDED,
                    ReasonCode.DEADLINE_EXCEEDED,
                    (),
                    calls,
                )
                return (
                    failure,
                    BranchOutcome(
                        modality.value,
                        "DEADLINE_EXCEEDED",
                        attempts,
                        calls,
                        safe_code=ReasonCode.DEADLINE_EXCEEDED.value,
                    ),
                    calls,
                )
            attempts += 1
            try:
                prepared = port.prepare(context.query, capability)
                self._validate_prepared(context, modality, capability, prepared)
                request = VectorSearchRequest(
                    context.organization_id,
                    context.correlation_id,
                    context.authorization,
                    context.binding,
                    capability.profile_root,
                    prepared,
                    context.effective_filter,
                    context.budget.candidate_depth,
                    context.budget.requested_path,
                )
                calls += 1
                outcome = self._search_port.search(request)
                self._validate_outcome(context, modality, capability, outcome)
            except SemanticRetrieverError as error:
                if error.retryability is Retryability.WITHIN_DEADLINE and attempts < max_attempts:
                    continue
                status = _reason_status(error.reason)
                failure = self._failure(context, status, error.reason, (), calls)
                return (
                    failure,
                    BranchOutcome(
                        modality.value,
                        _branch_status(status),
                        attempts,
                        calls,
                        safe_code=error.reason.value,
                    ),
                    calls,
                )
            except (ValueError, TypeError):
                failure = self._failure(
                    context,
                    RetrievalStatus.INTEGRITY_MISMATCH,
                    ReasonCode.RESPONSE_INTEGRITY,
                    (),
                    calls,
                )
                return (
                    failure,
                    BranchOutcome(
                        modality.value,
                        "INTEGRITY_MISMATCH",
                        attempts,
                        calls,
                        safe_code=ReasonCode.RESPONSE_INTEGRITY.value,
                    ),
                    calls,
                )
            if outcome.status is SearchStatus.OK:
                return (
                    outcome,
                    BranchOutcome(modality.value, "OK", attempts, calls, outcome.search_path.value),
                    calls,
                )
            status, reason = _SEARCH_STATUS_MAP[outcome.status]
            if outcome.retryable and attempts < max_attempts:
                continue
            failure = self._failure(context, status, reason, (), calls)
            return (
                failure,
                BranchOutcome(
                    modality.value,
                    _branch_status(status),
                    attempts,
                    calls,
                    outcome.search_path.value,
                    reason.value,
                ),
                calls,
            )
        raise AssertionError("finite attempt loop exhausted unexpectedly")

    @staticmethod
    def _validate_prepared(
        context: ExecutionContext,
        modality: Modality,
        capability: PreparationCapability,
        prepared: PreparedLexicalQuery | PreparedDenseQuery,
    ) -> None:
        if (
            prepared.profile_root != capability.profile_root
            or prepared.query_checksum != context.query.checksum
        ):
            raise DependencyError(
                ReasonCode.PROFILE_MISMATCH,
                "prepared query profile or checksum differs",
            )
        if modality is Modality.LEXICAL:
            if not isinstance(prepared, PreparedLexicalQuery):
                raise DependencyError(ReasonCode.QUERY_INVALID, "lexical preparation type differs")
            if (
                prepared.analyzer_root != capability.analyzer_root
                or prepared.vocabulary_root != capability.vocabulary_root
            ):
                raise DependencyError(ReasonCode.PROFILE_MISMATCH, "lexical roots differ")
        elif not isinstance(prepared, PreparedDenseQuery):
            raise DependencyError(ReasonCode.QUERY_INVALID, "dense preparation type differs")
        elif (
            prepared.model_id != capability.model_id
            or prepared.model_revision != capability.model_revision
            or prepared.preprocessing_fingerprint != capability.preprocessing_fingerprint
        ):
            raise DependencyError(ReasonCode.PROFILE_MISMATCH, "dense model metadata differs")

    @staticmethod
    def _validate_outcome(
        context: ExecutionContext,
        modality: Modality,
        capability: PreparationCapability,
        outcome: VectorSearchOutcome,
    ) -> None:
        if outcome.modality is not modality or outcome.profile_root != capability.profile_root:
            raise ValueError("search outcome modality or profile differs")
        if outcome.status is SearchStatus.OK:
            if outcome.safe_error_code is not None:
                raise ValueError("successful outcome cannot carry an error")
            validate_ranked_list(outcome.candidates, modality)
            if len(outcome.candidates) > context.budget.candidate_depth:
                raise ValueError("search outcome exceeds candidate depth")
            for candidate in outcome.candidates:
                identity = candidate.identity
                metadata = candidate.metadata
                binding = context.binding
                if (
                    identity.organization_id != context.organization_id
                    or identity.scope_key != binding.scope_key
                    or identity.manifest_id != binding.manifest_id
                    or identity.manifest_version != binding.manifest_version
                    or identity.profile_root != capability.profile_root
                    or metadata.manifest_checksum != binding.manifest_checksum
                    or (binding.mode.value == "CURRENT" and metadata.membership_state != "CURRENT")
                    or not context.effective_filter.allows(
                        asset_id=metadata.asset_id,
                        document_id=metadata.document_id,
                        document_type=metadata.document_type,
                        classification=metadata.classification,
                    )
                ):
                    raise ValueError("search candidate binding differs")
        elif outcome.candidates or outcome.safe_error_code is None:
            raise ValueError("failed outcome must have no candidates and one safe error")

    @staticmethod
    def _failure(
        context: ExecutionContext,
        status: RetrievalStatus,
        reason: ReasonCode,
        outcomes: tuple[BranchOutcome, ...],
        calls: int = 0,
    ) -> RetrievalResult:
        return RetrievalResult(
            status,
            branch_outcomes=outcomes,
            search_call_count=calls,
            warning_codes=context.planner_warning_codes,
            error_code=reason,
            error_message="semantic retrieval could not be completed",
        )


_SEARCH_STATUS_MAP = {
    SearchStatus.DENIED: (RetrievalStatus.DENIED, ReasonCode.ACCESS_DENIED),
    SearchStatus.NOT_READY: (RetrievalStatus.NOT_READY, ReasonCode.PREPARATION_NOT_READY),
    SearchStatus.FAILED: (RetrievalStatus.FAILED, ReasonCode.DEPENDENCY_FAILURE),
}


def _reason_status(reason: ReasonCode) -> RetrievalStatus:
    return {
        ReasonCode.ACCESS_DENIED: RetrievalStatus.DENIED,
        ReasonCode.TENANT_MISMATCH: RetrievalStatus.TENANT_MISMATCH,
        ReasonCode.VISIBILITY_MISMATCH: RetrievalStatus.VISIBILITY_MISMATCH,
        ReasonCode.PROFILE_MISMATCH: RetrievalStatus.PROFILE_MISMATCH,
        ReasonCode.QUERY_INVALID: RetrievalStatus.QUERY_INVALID,
        ReasonCode.POLICY_FILTER_UNSUPPORTED: RetrievalStatus.POLICY_FILTER_UNSUPPORTED,
        ReasonCode.DEADLINE_EXCEEDED: RetrievalStatus.DEADLINE_EXCEEDED,
        ReasonCode.CANCELLED: RetrievalStatus.CANCELLED,
        ReasonCode.PREPARATION_NOT_READY: RetrievalStatus.NOT_READY,
    }.get(reason, RetrievalStatus.FAILED)


BranchStatus = Literal[
    "OK",
    "DENIED",
    "NOT_READY",
    "FAILED",
    "PROFILE_MISMATCH",
    "VISIBILITY_MISMATCH",
    "QUERY_INVALID",
    "INTEGRITY_MISMATCH",
    "DEADLINE_EXCEEDED",
]


def _branch_status(status: RetrievalStatus) -> BranchStatus:
    return _BRANCH_STATUS_MAP.get(status, "FAILED")


_BRANCH_STATUS_MAP: dict[RetrievalStatus, BranchStatus] = {
    RetrievalStatus.DENIED: "DENIED",
    RetrievalStatus.NOT_READY: "NOT_READY",
    RetrievalStatus.FAILED: "FAILED",
    RetrievalStatus.PROFILE_MISMATCH: "PROFILE_MISMATCH",
    RetrievalStatus.VISIBILITY_MISMATCH: "VISIBILITY_MISMATCH",
    RetrievalStatus.QUERY_INVALID: "QUERY_INVALID",
    RetrievalStatus.INTEGRITY_MISMATCH: "INTEGRITY_MISMATCH",
    RetrievalStatus.DEADLINE_EXCEEDED: "DEADLINE_EXCEEDED",
}


def _zero_call_outcomes(context: ExecutionContext, reason: ReasonCode) -> tuple[BranchOutcome, ...]:
    """Represent request-level fail-closed gates without implying branch execution."""
    return tuple(
        BranchOutcome(
            branch.modality.value,
            "FAILED",
            attempt_count=0,
            search_call_count=0,
            safe_code=reason.value,
        )
        for branch in context.branches
    )


__all__ = ["RetrieveSemantic"]
