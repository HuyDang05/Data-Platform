"""Disabled-by-default composition for the stateless L4-M06 boundary.

Each capability needs both its flag and a real producer adapter. A flag without an adapter keeps
the honest ``ADAPTER-NOT-WIRED`` answer; an adapter without a flag is never called.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, cast, get_args

from .application.ports import (
    CurrentHeadAuthorityPort,
    LineageReadPort,
    PinnedSnapshotAuthorityPort,
    ReceiptEligibilityPort,
    SnapshotRevalidationPort,
    TypedReferenceResolverPort,
)
from .application.resolve_snapshot import ResolveSnapshot, SnapshotDecision
from .application.revalidate_snapshot import RevalidateSnapshot
from .application.trace_lineage import TraceTypedLineage
from .domain.bindings import VerifiedSnapshotBinding
from .domain.capabilities import CapabilityProof, FilterProof
from .domain.completeness import EvidenceChain
from .domain.references import ExactReference
from .domain.values import AuthorizedContext, ExecutionBudget, VersionRef
from .infrastructure.m01_binding import to_snapshot_intent
from .infrastructure.m02_step import to_budget, to_typed_reference
from .infrastructure.m08_context import to_authorized_context
from .public.v1.authority import (
    AuthorityStatus,
    SnapshotAuthorityRequestV1,
    SnapshotAuthorityResultV1,
)
from .public.v1.common import (
    OwnerCategory,
    Retryability,
    SafeErrorV1,
    VerifiedSnapshotBindingV1,
    VersionedRefV1,
)
from .public.v1.execution import MetadataLineageExecutionV1
from .public.v1.result import (
    EvidenceChainV1,
    ExactRefV1,
    MetadataLineageResultV1,
    ResultStatus,
    VerifiedLineageEdgeV1,
    VerifiedLineageNodeV1,
)


class SnapshotAuthorityPorts(
    CurrentHeadAuthorityPort,
    PinnedSnapshotAuthorityPort,
    ReceiptEligibilityPort,
    SnapshotRevalidationPort,
    Protocol,
):
    """One producer adapter serving every snapshot authority operation."""


class LineagePorts(TypedReferenceResolverPort, LineageReadPort, Protocol):
    """One producer adapter resolving and reading typed lineage."""


_AUTHORITY_STATUSES = frozenset(get_args(AuthorityStatus))
_RESULT_STATUSES = frozenset(get_args(ResultStatus))
_NOT_RETRYABLE = frozenset({"DENIED", "CHECKSUM_MISMATCH", "REVOKED", "STALE_PIN", "NOT_FOUND"})


def _policy(value: Any) -> VersionedRefV1:
    policy_id = getattr(value, "id", None) or value.policy_id
    return VersionedRefV1(id=policy_id, version=value.version, checksum=value.checksum)


def _error(
    code: str,
    owner: OwnerCategory = "L3_M04",
    retry: Retryability = "RETRY_AFTER_DEPENDENCY_READY",
    detail: str | None = None,
) -> SafeErrorV1:
    return SafeErrorV1(
        code=code,
        retryability=retry,
        owner_category=owner,
        safe_detail_code=None if detail is None else detail[:128],
    )


def _status_error(status: str, detail: str | None) -> SafeErrorV1:
    retry: Retryability = (
        "NOT_RETRYABLE"
        if status in _NOT_RETRYABLE
        else "RETRY_AFTER_CONTEXT_CHANGE"
        if status == "RETRY_WHOLE_REQUEST"
        else "RETRY_AFTER_DEPENDENCY_READY"
    )
    return _error(f"L4-M06-{status.replace('_', '-')}", retry=retry, detail=detail)


def _public_binding(binding: VerifiedSnapshotBinding) -> VerifiedSnapshotBindingV1:
    return VerifiedSnapshotBindingV1(
        binding_ref=binding.binding_ref,
        organization_id=binding.organization_id,
        scope_key=binding.scope_key,
        selector_mode=cast(Any, str(binding.selector_mode)),
        manifest_id=binding.manifest_id,
        manifest_version=binding.manifest_version,
        manifest_checksum=binding.manifest_checksum,
        receipt_id=binding.receipt_id,
        receipt_checksum=binding.receipt_checksum,
        head_token=binding.head_token,
        store_projection_versions=dict(binding.store_projection_versions),
        attestation_ref=binding.attestation_ref,
    )


def _exact(value: ExactReference) -> ExactRefV1:
    return ExactRefV1(
        kind=str(value.kind),
        public_id=value.public_id,
        version=value.version,
        checksum=value.checksum,
    )


def _version_ref(value: VersionRef) -> VersionedRefV1:
    return VersionedRefV1(id=value.id, version=value.version, checksum=value.checksum)


def _public_chain(chain: EvidenceChain) -> EvidenceChainV1:
    decision = chain.decision
    return EvidenceChainV1(
        chain_id=chain.chain_id,
        anchor=_exact(chain.anchor),
        claim_kind=cast(Any, chain.claim_kind),
        completeness=cast(Any, decision.completeness.value),
        rule_profile_ref=_version_ref(chain.rule_profile),
        nodes=tuple(
            VerifiedLineageNodeV1(
                reference=_exact(node.reference),
                state=cast(Any, node.state),
                producer_ref=_version_ref(node.producer),
                classification=cast(Any, node.classification),
            )
            for node in chain.nodes
        ),
        edges=tuple(
            VerifiedLineageEdgeV1(
                edge_id=edge.edge_id,
                kind=edge.kind,
                from_ref=_exact(edge.from_ref),
                to_ref=_exact(edge.to_ref),
                checksum=edge.checksum,
                state=cast(Any, edge.state),
                required=edge.required,
                missing_reason=edge.missing_reason,
            )
            for edge in chain.edges
        ),
        locator=None,
        missing_link_codes=decision.missing_link_codes,
        m07_instruction=cast(Any, decision.m07_instruction),
    )


def _authority_budget(request: SnapshotAuthorityRequestV1) -> ExecutionBudget:
    value = request.budget
    return ExecutionBudget(
        value.remaining_deadline_ms, value.port_timeout_ms, value.max_attempts, value.max_calls
    )


def _authority_capability(request: SnapshotAuthorityRequestV1) -> CapabilityProof:
    value = request.capability
    return CapabilityProof(
        VersionRef(value.producer_contract, 1, value.producer_checksum),
        value.state,
        tuple(value.supported_operations),
        tuple(value.supported_selector_modes),
        receipt_attestation=value.receipt_attestation,
    )


@dataclass(frozen=True, slots=True)
class MetadataLineageRetrieverFacade:
    authority_enabled: bool = False
    catalog_enabled: bool = False
    lineage_enabled: bool = False
    revalidation_enabled: bool = False
    snapshot_authority: SnapshotAuthorityPorts | None = None
    lineage: LineagePorts | None = None

    def authority(self, request: SnapshotAuthorityRequestV1) -> SnapshotAuthorityResultV1:
        enabled = (
            self.revalidation_enabled
            if request.operation == "REVALIDATE"
            else self.authority_enabled
        )
        if not enabled or self.snapshot_authority is None:
            code = "L4-M06-CAPABILITY-NOT-READY" if not enabled else "L4-M06-ADAPTER-NOT-WIRED"
            return self._authority_terminal(request, "NOT_READY", _error(code), 0)
        try:
            context = to_authorized_context(request.authorization)
            intent = to_snapshot_intent(context.organization_id, request.intent)
            capability = _authority_capability(request)
            budget = _authority_budget(request)
            port = self.snapshot_authority
            if isinstance(intent, VerifiedSnapshotBinding):
                decision = RevalidateSnapshot(port).execute(context, intent, capability, budget)
            else:
                decision = ResolveSnapshot(port, port, port).execute(
                    context, intent, capability, budget
                )
        except ValueError:
            return self._authority_terminal(
                request,
                "NOT_READY",
                _error("L4-M06-AUTHORITY-CONTEXT-INVALID", owner="L4_M06"),
                0,
            )
        return self._authority_result(request, decision)

    def _authority_result(
        self, request: SnapshotAuthorityRequestV1, decision: SnapshotDecision
    ) -> SnapshotAuthorityResultV1:
        calls = min(decision.port_call_count, 3)
        status = decision.status if decision.status in _AUTHORITY_STATUSES else "NOT_READY"
        if status in {"SUCCEEDED", "STILL_ELIGIBLE"} and decision.binding is not None:
            return SnapshotAuthorityResultV1(
                request_id=request.request_id,
                correlation_id=request.correlation_id,
                operation=request.operation,
                status=cast(AuthorityStatus, status),
                policy_ref=_policy(request.authorization.policy),
                binding=_public_binding(decision.binding),
                safe_error=None,
                attempt_count=calls,
                port_call_count=calls,
            )
        if status in {"SUCCEEDED", "STILL_ELIGIBLE"}:
            status = "NOT_READY"
        return self._authority_terminal(
            request, status, _status_error(status, decision.safe_detail_code), calls
        )

    @staticmethod
    def _authority_terminal(
        request: SnapshotAuthorityRequestV1, status: str, error: SafeErrorV1, calls: int
    ) -> SnapshotAuthorityResultV1:
        return SnapshotAuthorityResultV1(
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            operation=request.operation,
            status=cast(AuthorityStatus, status),
            policy_ref=_policy(request.authorization.policy),
            binding=None,
            safe_error=error,
            attempt_count=calls,
            port_call_count=calls,
        )

    def execute(self, request: MetadataLineageExecutionV1) -> MetadataLineageResultV1:
        if request.operation == "TRACE_LINEAGE" and self.lineage_enabled and self.lineage:
            return self._trace(request, self.lineage)
        enabled = (
            self.catalog_enabled if request.operation == "READ_CATALOG" else self.lineage_enabled
        )
        status: ResultStatus
        if request.operation == "READ_CATALOG":
            status = "POLICY_FILTER_UNSUPPORTED" if not enabled else "STORE_UNAVAILABLE"
            code = "L4-M06-POLICY-FILTER-UNSUPPORTED" if not enabled else "L4-M06-ADAPTER-NOT-WIRED"
        else:
            status = "STORE_UNAVAILABLE"
            code = "L4-M06-CAPABILITY-NOT-READY" if not enabled else "L4-M06-ADAPTER-NOT-WIRED"
        return self._terminal(request, status, code, _error(code), 0)

    def _trace(
        self, request: MetadataLineageExecutionV1, lineage: LineagePorts
    ) -> MetadataLineageResultV1:
        directive = request.directive
        if directive.directive_kind != "LINEAGE":  # guarded by the contract validator
            raise ValueError("lineage directive required")
        try:
            context: AuthorizedContext = to_authorized_context(request.authorization)
            binding = VerifiedSnapshotBinding(**request.binding.model_dump())
            reference = to_typed_reference(directive.reference)
            capability_value = request.capability
            capability = CapabilityProof(
                VersionRef(
                    capability_value.producer_ref.id,
                    capability_value.producer_ref.version,
                    capability_value.producer_ref.checksum,
                ),
                capability_value.state,
                tuple(capability_value.supported_operations),
                tuple(capability_value.supported_selector_modes),
                tuple(capability_value.supported_anchor_kinds),
                capability_value.cursor_profile,
            )
            proofs = tuple(
                FilterProof(
                    item.dimension,
                    item.state,
                    VersionRef(
                        item.producer_ref.id, item.producer_ref.version, item.producer_ref.checksum
                    ),
                )
                for item in request.filter_proofs
            )
            budget = to_budget(
                request.budget,
                max_depth=directive.max_depth,
                max_edges=directive.max_edges,
                limit=directive.limit,
            )
            outcome = TraceTypedLineage(lineage, lineage).execute(
                context,
                binding,
                reference,
                directive.claim_kind,
                directive.direction,
                capability,
                proofs,
                budget,
            )
        except ValueError:
            code = "L4-M06-PRODUCER-INTEGRITY"
            return self._terminal(
                request, "CHECKSUM_MISMATCH", code, _error(code, retry="NOT_RETRYABLE"), 1
            )
        status = outcome.status if outcome.status in _RESULT_STATUSES else "STORE_UNAVAILABLE"
        called = 0 if outcome.safe_detail_code == "CAPABILITY_NOT_READY" else 1
        if status in {"SUCCEEDED_COMPLETE", "SUCCEEDED_PARTIAL"}:
            return MetadataLineageResultV1(
                request_id=request.request_id,
                correlation_id=request.correlation_id,
                plan_id=request.plan_id,
                step_id=request.step_id,
                operation=request.operation,
                status=cast(ResultStatus, status),
                policy_ref=_policy(request.authorization.policy),
                binding_ref=request.binding.binding_ref,
                catalog_items=(),
                chains=tuple(_public_chain(chain) for chain in outcome.chains),
                next_cursor=None,
                warning_code=("L4-M06-PARTIAL-LINEAGE" if status == "SUCCEEDED_PARTIAL" else None),
                safe_error=None,
                attempt_count=1,
                port_call_count=1,
                page_count=1,
            )
        code = f"L4-M06-{status.replace('_', '-')}"
        return self._terminal(
            request, status, code, _status_error(status, outcome.safe_detail_code), called
        )

    @staticmethod
    def _terminal(
        request: MetadataLineageExecutionV1,
        status: str,
        code: str,
        error: SafeErrorV1,
        calls: int,
    ) -> MetadataLineageResultV1:
        return MetadataLineageResultV1(
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            plan_id=request.plan_id,
            step_id=request.step_id,
            operation=request.operation,
            status=cast(ResultStatus, status),
            policy_ref=_policy(request.authorization.policy),
            binding_ref=request.binding.binding_ref,
            catalog_items=(),
            chains=(),
            next_cursor=None,
            warning_code=code,
            safe_error=error,
            attempt_count=calls,
            port_call_count=calls,
            page_count=0,
        )


def build_metadata_lineage_retriever(
    *,
    authority_enabled: bool = False,
    catalog_enabled: bool = False,
    lineage_enabled: bool = False,
    revalidation_enabled: bool = False,
    snapshot_authority: SnapshotAuthorityPorts | None = None,
    lineage: LineagePorts | None = None,
) -> MetadataLineageRetrieverFacade:
    return MetadataLineageRetrieverFacade(
        authority_enabled,
        catalog_enabled,
        lineage_enabled,
        revalidation_enabled,
        snapshot_authority,
        lineage,
    )


__all__ = [
    "LineagePorts",
    "MetadataLineageRetrieverFacade",
    "SnapshotAuthorityPorts",
    "build_metadata_lineage_retriever",
]
