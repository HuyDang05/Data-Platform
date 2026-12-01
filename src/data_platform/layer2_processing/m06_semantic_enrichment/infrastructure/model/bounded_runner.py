"""Explicit bounded semantic runner with no implicit tools or profiles."""

from collections.abc import Callable
from enum import StrEnum

from data_platform.layer2_processing.m06_semantic_enrichment.ports.model import (
    ModelRequest,
    ModelResult,
    ModelRunnerPort,
)


class ExecutionMode(StrEnum):
    RULE_ONLY = "RULE_ONLY"
    SINGLE_AGENT = "SINGLE_AGENT"
    MULTI_AGENT = "MULTI_AGENT"


class BoundedModelRunner:
    def __init__(
        self,
        model: ModelRunnerPort | None,
        *,
        allowed_read_tools: dict[str, Callable[[str], bytes]] | None = None,
        maximum_calls: int = 4,
    ) -> None:
        if maximum_calls < 1 or maximum_calls > 4:
            raise ValueError("model call cap must be between one and four")
        self._model = model
        self._tools = dict(allowed_read_tools or {})
        self._maximum_calls = maximum_calls

    @property
    def allowed_tools(self) -> tuple[str, ...]:
        return tuple(sorted(self._tools))

    def run(
        self, mode: ExecutionMode, requests: tuple[ModelRequest, ...]
    ) -> tuple[ModelResult, ...]:
        if mode == ExecutionMode.RULE_ONLY:
            if requests:
                raise ValueError("RULE_ONLY cannot issue model requests")
            return ()
        if self._model is None:
            raise ValueError("BLOCKED_CONFIGURATION: pinned model adapter is unavailable")
        limit = 1 if mode == ExecutionMode.SINGLE_AGENT else self._maximum_calls
        if len(requests) > limit:
            raise ValueError("model call budget exceeded")
        return tuple(self._model.run(request) for request in requests)

    def read_tool(self, name: str, reference: str) -> bytes:
        try:
            return self._tools[name](reference)
        except KeyError as error:
            raise PermissionError("model tool is not allowlisted") from error
