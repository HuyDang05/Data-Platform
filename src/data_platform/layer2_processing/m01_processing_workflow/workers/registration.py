"""Explicit worker registration descriptor; importing it mounts nothing."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WorkerRegistration:
    queue: str
    tasks: tuple[str, ...]
    enabled: bool


def processing_workflow_registration(
    *, checkpoint_approved: bool, runtime_enabled: bool
) -> WorkerRegistration:
    enabled = checkpoint_approved and runtime_enabled
    return WorkerRegistration(
        "layer2.processing-workflow.v1",
        (
            "consume_manifest",
            "apply_step_status",
            "control_run",
            "dispatch_ready_steps",
            "recover_leases",
        ),
        enabled,
    )


__all__ = ["WorkerRegistration", "processing_workflow_registration"]
