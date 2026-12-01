"""Compatibility guard for the current DRAFT M02 plan contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..domain.execution import ExecutionContext, FailureBehavior, Necessity
from ..domain.values import ExecutionBudget, FullSnapshotBinding, StructuredDirective, VersionRef
from ..public.v1.retrieval import StructuredExecutionRequestV1


@dataclass(frozen=True, slots=True)
class ProducerContractGap:
    missing_fields: tuple[str, ...]

    @classmethod
    def from_m02_types(cls, step_type: type[Any], binding_type: type[Any]) -> ProducerContractGap:
        missing: list[str] = []
        if "structured_query" not in getattr(step_type, "model_fields", {}):
            missing.append("structured_query")
        if "projection_version" not in getattr(binding_type, "model_fields", {}):
            missing.append("projection_version")
        return cls(tuple(sorted(missing)))

    @property
    def executable(self) -> bool:
        return not self.missing_fields


def to_execution_context(request: StructuredExecutionRequestV1) -> ExecutionContext:
    """Translate the reviewed future M02/M08 execution envelope without inference."""
    query = request.structured_query.model_dump(exclude={"query_kind"})
    binding = request.binding
    return ExecutionContext(
        request_id=request.request_id,
        correlation_id=request.correlation_id,
        plan_id=request.plan_id,
        step_id=request.step.step_id,
        policy=VersionRef(request.policy.id, request.policy.version, request.policy.checksum),
        binding=FullSnapshotBinding(
            binding.binding_ref,
            binding.organization_id,
            binding.scope_key,
            binding.selector_mode,
            binding.manifest_id,
            binding.manifest_version,
            binding.manifest_checksum,
            binding.receipt_id,
            binding.receipt_checksum,
            binding.projection_version,
        ),
        directive=StructuredDirective(request.structured_query.query_kind, query),
        budget=ExecutionBudget(request.budget.remaining_deadline_ms, request.budget.page_size),
        necessity=Necessity(request.step.necessity),
        on_failure=FailureBehavior(request.step.on_failure),
    )


__all__ = ["ProducerContractGap", "to_execution_context"]
