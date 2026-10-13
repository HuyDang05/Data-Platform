"""PostgreSQL connector infrastructure."""

from .composition import build_postgresql_validation_discovery
from .validation_discovery import PostgreSQLValidationDiscoveryAdapter

__all__ = ["PostgreSQLValidationDiscoveryAdapter", "build_postgresql_validation_discovery"]
