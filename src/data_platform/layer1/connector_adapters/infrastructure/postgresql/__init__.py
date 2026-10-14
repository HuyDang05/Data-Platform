"""PostgreSQL connector infrastructure."""

from .composition import build_postgresql_validation_discovery
from .validation_discovery import PostgreSQLValidationDiscoveryAdapter

__all__ = ["PostgreSQLValidationDiscoveryAdapter", "build_postgresql_validation_discovery"]
from .composition import build_operational_postgresql_adapter
from .credentials import FileCredentialResolver, UsernamePasswordCredential
from .operational import PostgreSQLOperationalAdapter

__all__ = [
    "FileCredentialResolver",
    "PostgreSQLOperationalAdapter",
    "UsernamePasswordCredential",
    "build_operational_postgresql_adapter",
]
