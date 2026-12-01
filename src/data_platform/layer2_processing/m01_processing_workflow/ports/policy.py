"""Workflow policy resolution port."""

from typing import Protocol

from data_platform.layer2_processing.m01_processing_workflow.domain import WorkflowPolicy


class WorkflowPolicyResolver(Protocol):
    def resolve(self, organization_id: str) -> WorkflowPolicy: ...


__all__ = ["WorkflowPolicyResolver"]
