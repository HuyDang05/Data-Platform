"""Deterministic protocol-only consumers; no downstream business algorithm lives here."""

from data_platform.layer2.processing_workflow.public.v1 import ProcessingStepCommandV1


def acknowledge(command: ProcessingStepCommandV1) -> tuple[str, str, int]:
    return command.target_module, command.semantic_effect_key, command.fencing_token


__all__ = ["acknowledge"]
