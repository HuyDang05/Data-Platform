"""Tenant-isolation helpers that do not disclose foreign identities."""

from data_platform.layer2.processing_workflow.domain.errors import WorkflowError


def require_organization(expected: str, actual: str) -> None:
    if expected != actual:
        raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")


__all__ = ["require_organization"]
