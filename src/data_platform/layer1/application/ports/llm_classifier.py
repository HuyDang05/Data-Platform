"""LLM classifier port. P1 default is disabled."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from data_platform.layer1.contracts.errors import ClassificationContractError, Layer1V5ErrorCode

DISABLED_LLM_PROFILE = "llm.disabled.v1"


class LlmClassifier(Protocol):
    profile_id: str

    def is_enabled(self) -> bool: ...

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]: ...


class DisabledLlmClassifier:
    profile_id = DISABLED_LLM_PROFILE

    def is_enabled(self) -> bool:
        return False

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]:
        del prompt
        raise ClassificationContractError(
            Layer1V5ErrorCode.LLM_BLOCKED_BY_POLICY,
            "Cloud and local LLM classification is disabled for this policy",
        )
