"""Capability-gated, stateless composition for L4-M07."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from .application import AdaptedBatch, ComposeEvidence
from .domain import CompositionError, namespaced_sha256
from .infrastructure import adapt_m03, adapt_m04, adapt_m05, adapt_m06, validate_authority
from .infrastructure.m08_post import M08PostConsumer, post_handoff
from .public.v1 import ComposedContextV1, ComposeEvidenceRequestV1, SafeErrorV1
from .public.v1.common import OwnerCategory
from .public.v1.context import ExecutionDisposition

_ADAPTERS = {
    "data-platform.l4.m03.structured-result.v1": adapt_m03,
    "data-platform.l4.m04.semantic-result.v1": adapt_m04,
    "data-platform.l4.m05.graph-result.v1": adapt_m05,
    "data-platform.l4.m06.metadata-lineage-result.v1": adapt_m06,
}


@dataclass(frozen=True, slots=True)
class ContextEvidenceComposerFacade:
    enabled: bool = False

    def compose(self, request: ComposeEvidenceRequestV1) -> ComposedContextV1:
        if not self.enabled:
            return self._terminal(
                request,
                disposition="REQUIRED_DEPENDENCY_BLOCKED",
                code="L4-M07-CAPABILITY-NOT-READY",
                retryable=True,
            )
        try:
            validate_authority(request)
            batches: list[AdaptedBatch] = []
            for outcome in sorted(request.branch_outcomes, key=lambda item: item.ordinal):
                batches.append(_ADAPTERS[outcome.producer_contract](request, outcome))
            return ComposeEvidence().compose(request, tuple(batches))
        except CompositionError as error:
            return self._terminal(
                request,
                disposition=(
                    "POLICY_CONCEAL_REQUIRED"
                    if error.code.value == "L4-M07-POLICY-CONTEXT-UNUSABLE"
                    else "INTEGRITY_REJECTED"
                ),
                code=error.code.value,
                retryable=error.retryable,
                owner=cast(OwnerCategory, error.owner_category),
            )

    def compose_for_post(
        self, request: ComposeEvidenceRequestV1, *, consumer: M08PostConsumer
    ) -> object:
        """Compose provisional evidence and require an explicit M08 consumer before handoff."""

        return post_handoff(self.compose(request), consumer=consumer)

    @staticmethod
    def _terminal(
        request: ComposeEvidenceRequestV1,
        *,
        disposition: ExecutionDisposition,
        code: str,
        retryable: bool,
        owner: OwnerCategory = "L4_M07",
    ) -> ComposedContextV1:
        fingerprint = namespaced_sha256(
            "data-platform.l4.m07.composed-context.v1",
            {
                "request_id": request.request_id,
                "plan_id": request.plan.plan_id,
                "disposition": disposition,
                "code": code,
            },
        )
        return ComposedContextV1(
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            plan_id=request.plan.plan_id,
            policy=request.authorization.policy,
            bindings=request.bindings,
            rule_profile=request.rule_profile,
            template_profile=request.template_profile,
            content_status="NOT_APPLICABLE",
            execution_disposition=disposition,
            evidence=(),
            assertions=(),
            support_links=(),
            conflicts=(),
            redaction_addresses=(),
            warning_codes=(),
            safe_error=SafeErrorV1(
                code=code,
                retryable=retryable,
                owner_category=owner,
            ),
            output_fingerprint=fingerprint,
        )


def build_context_evidence_composer(*, enabled: bool = False) -> ContextEvidenceComposerFacade:
    return ContextEvidenceComposerFacade(enabled=enabled)


__all__ = ["ContextEvidenceComposerFacade", "build_context_evidence_composer"]
