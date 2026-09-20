"""Disabled LLM adapter profile `llm.disabled.v1`."""

from data_platform.layer1.application.ports.llm_classifier import (
    DISABLED_LLM_PROFILE,
    DisabledLlmClassifier,
)

__all__ = ("DISABLED_LLM_PROFILE", "DisabledLlmClassifier")
