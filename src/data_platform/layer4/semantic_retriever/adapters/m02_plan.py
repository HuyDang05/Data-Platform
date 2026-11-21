"""Lossless M01/M02 assembled-execution to domain translation."""

from ..application.ports import PreparationCapability
from ..domain.bindings import (
    AuthorizationContext,
    EffectiveFilter,
    FilterDimension,
    FilterProof,
    ProofState,
    SnapshotBinding,
)
from ..domain.execution import ExecutionContext
from ..domain.values import (
    BranchRef,
    Classification,
    ExecutionBudget,
    Modality,
    Necessity,
    QueryData,
    SelectorMode,
    SemanticMode,
    VersionRef,
)
from ..public.v1.retrieval import SemanticExecutionRequestV1


def to_execution_context(
    request: SemanticExecutionRequestV1,
) -> tuple[ExecutionContext, dict[Modality, PreparationCapability]]:
    authorization = request.authorization
    binding = request.binding
    context = ExecutionContext(
        request.request_id,
        request.correlation_id,
        request.organization_id,
        request.plan_id,
        SemanticMode(request.selected_mode),
        tuple(
            BranchRef(
                item.step_id,
                Modality(item.modality),
                Necessity(item.necessity),
                item.on_failure,
                item.profile_root,
            )
            for item in request.branches
        ),
        QueryData(request.query.text, request.query.query_checksum),
        AuthorizationContext(
            authorization.principal_id,
            authorization.organization_id,
            authorization.roles,
            authorization.purpose_code,
            VersionRef(
                authorization.policy.id,
                authorization.policy.version,
                authorization.policy.checksum,
            ),
            authorization.permitted_scope_keys,
            authorization.obligation_codes,
        ),
        SnapshotBinding(
            SelectorMode(binding.mode),
            binding.binding_ref,
            binding.organization_id,
            binding.scope_key,
            binding.manifest_id,
            binding.manifest_version,
            binding.manifest_checksum,
            getattr(binding, "receipt_id", None),
            getattr(binding, "receipt_checksum", None),
            getattr(binding, "projection_version", None),
            getattr(binding, "historical_access_reason", None),
        ),
        EffectiveFilter(
            request.effective_filter.asset_ids,
            request.effective_filter.document_ids,
            request.effective_filter.document_types,
            tuple(Classification(item) for item in request.effective_filter.classifications),
        ),
        tuple(
            FilterProof(
                FilterDimension(item.dimension),
                ProofState(item.state),
                item.producer_contract_checksum,
                item.safe_detail_code,
            )
            for item in request.filter_proofs
        ),
        ExecutionBudget(
            request.budget.candidate_depth,
            request.budget.top_k,
            request.budget.remaining_deadline_ms,
            request.budget.max_transient_retries,
            request.budget.requested_path,
        ),
        request.planner_warning_codes,
    )
    capabilities = {
        Modality(item.modality): PreparationCapability(
            Modality(item.modality),
            item.state,
            VersionRef(item.producer.id, item.producer.version, item.producer.checksum),
            item.profile_root,
            item.analyzer_root,
            item.vocabulary_root,
            item.model_id,
            item.model_revision,
            item.preprocessing_fingerprint,
            item.dimension,
        )
        for item in request.preparation_capabilities
    }
    return context, capabilities


__all__ = ["to_execution_context"]
