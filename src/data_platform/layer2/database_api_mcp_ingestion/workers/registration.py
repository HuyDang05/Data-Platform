"""Side-effect-free M02 worker registration decision."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DatabaseApiMcpIngestionRegistration:
    enabled: bool
    queue: str = "layer2.m02.nosql-ingestion.v1"


def database_api_mcp_ingestion_registration(
    *,
    contract_bridge_passed: bool,
    runtime_enabled: bool,
    checkpoint_approved: bool,
) -> DatabaseApiMcpIngestionRegistration:
    return DatabaseApiMcpIngestionRegistration(
        contract_bridge_passed and runtime_enabled and checkpoint_approved
    )


__all__ = ["DatabaseApiMcpIngestionRegistration", "database_api_mcp_ingestion_registration"]
