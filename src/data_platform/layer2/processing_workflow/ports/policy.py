"""Workflow policy resolution port."""

from typing import Protocol

from data_platform.layer2.processing_workflow.domain import WorkflowPolicy


class WorkflowPolicyResolver(Protocol):
    def resolve(self, organization_id: str) -> WorkflowPolicy: ...


__all__ = ["WorkflowPolicyResolver"]
