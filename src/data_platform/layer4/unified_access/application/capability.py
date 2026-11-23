"""Fail-closed capability projection."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from ..ports.runtime import ReadinessPort
from ..public.v1 import CapabilityStateV1, KnowledgeCapabilitySnapshotV1

CapabilityName = Literal["CURATED", "VECTOR", "GRAPH", "LINEAGE", "POLICY"]

_DEPENDENCIES: dict[CapabilityName, str] = {
    "CURATED": "structured",
    "VECTOR": "semantic",
    "GRAPH": "graph",
    "LINEAGE": "lineage",
    "POLICY": "policy",
}


class ReadKnowledgeCapabilities:
    def __init__(self, readiness: ReadinessPort) -> None:
        self._readiness = readiness

    def execute(self, observed_at: datetime) -> KnowledgeCapabilitySnapshotV1:
        capabilities: dict[CapabilityName, CapabilityStateV1] = {}
        for public_name, dependency in _DEPENDENCIES.items():
            version = self._readiness.contract_version(dependency)
            checkpoint = self._readiness.accepted_checkpoint(dependency)
            ready = self._readiness.dependency_ready(dependency)
            if ready and version and checkpoint:
                value = CapabilityStateV1(
                    state="AVAILABLE",
                    maturity="ACCEPTED",
                    contract_version=version,
                    checkpoint_ref=checkpoint,
                    reason_code="READY",
                )
            else:
                value = CapabilityStateV1(
                    state="UNAVAILABLE",
                    maturity="BLOCKED" if version else "MISSING",
                    contract_version=version,
                    checkpoint_ref=checkpoint,
                    reason_code="CHECKPOINT_NOT_ACCEPTED" if version else "CONTRACT_MISSING",
                )
            capabilities[public_name] = value
        return KnowledgeCapabilitySnapshotV1(
            observed_at=observed_at,
            capabilities=capabilities,
        )


__all__ = ["ReadKnowledgeCapabilities"]
