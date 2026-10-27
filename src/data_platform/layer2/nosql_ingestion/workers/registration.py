"""Side-effect-free M02 worker registration decision."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NoSqlIngestionRegistration:
    enabled: bool
    queue: str = "layer2.m02.nosql-ingestion.v1"


def nosql_ingestion_registration(
    *, contract_bridge_passed: bool, runtime_enabled: bool, checkpoint_approved: bool,
) -> NoSqlIngestionRegistration:
    return NoSqlIngestionRegistration(
        contract_bridge_passed and runtime_enabled and checkpoint_approved
    )


__all__ = ["NoSqlIngestionRegistration", "nosql_ingestion_registration"]
