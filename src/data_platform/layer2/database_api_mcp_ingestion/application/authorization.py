"""Non-disclosing organization checks."""

from data_platform.layer2.database_api_mcp_ingestion.domain.errors import IngestionError


def require_organization(expected: str, actual: str) -> None:
    if expected != actual:
        raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")


__all__ = ["require_organization"]
