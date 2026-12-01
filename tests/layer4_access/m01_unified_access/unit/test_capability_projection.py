from datetime import UTC, datetime

from data_platform.layer4_access.m01_unified_access.application.capability import (
    ReadKnowledgeCapabilities,
)


class Readiness:
    def dependency_ready(self, name: str) -> bool:
        return name == "structured"

    def contract_version(self, name: str) -> str | None:
        return "1.0" if name in {"structured", "graph"} else None

    def accepted_checkpoint(self, name: str) -> str | None:
        return "CP02" if name == "structured" else None


def test_capability_requires_readiness_contract_and_checkpoint() -> None:
    value = ReadKnowledgeCapabilities(Readiness()).execute(datetime.now(UTC))
    assert value.capabilities["CURATED"].state == "AVAILABLE"
    assert value.capabilities["GRAPH"].state == "UNAVAILABLE"
    assert value.capabilities["POLICY"].state == "UNAVAILABLE"
