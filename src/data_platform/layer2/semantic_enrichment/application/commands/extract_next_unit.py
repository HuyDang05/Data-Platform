"""Generate one bounded candidate unit in rule or model mode."""

from data_platform.layer2.semantic_enrichment.domain.invocations import InvocationBudget
from data_platform.layer2.semantic_enrichment.ports.model import (
    ModelRequest,
    ModelResult,
    ModelRunnerPort,
)
from data_platform.layer2.semantic_enrichment.public.v1 import SemanticExecutionMode

from ..models import CandidateProposal


class ExtractNextUnit:
    def __init__(self, model_runner: ModelRunnerPort | None = None) -> None:
        self._model_runner = model_runner

    def __call__(
        self,
        mode: SemanticExecutionMode,
        candidates: tuple[CandidateProposal, ...],
        *,
        model_request: ModelRequest | None = None,
        budget: InvocationBudget | None = None,
    ) -> tuple[tuple[CandidateProposal, ...], InvocationBudget, ModelResult | None]:
        if len(candidates) > 100:
            raise ValueError("candidate work unit exceeds 100")
        current = budget or InvocationBudget()
        if mode == SemanticExecutionMode.RULE_ONLY:
            return candidates, current, None
        if self._model_runner is None or model_request is None:
            raise ValueError("model mode requires a runner and pinned request")
        reserved = current.reserve(
            input_tokens=model_request.input_token_limit,
            output_tokens=model_request.output_token_limit,
            evidence_lookups=min(2, len(model_request.evidence_refs)),
        )
        return candidates, reserved, self._model_runner.run(model_request)


__all__ = ["ExtractNextUnit"]
