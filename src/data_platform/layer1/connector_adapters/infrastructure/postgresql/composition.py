"""Module-local exact descriptor binding for the PostgreSQL M02 adapter."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import psycopg

from .credentials import FileCredentialResolver
from .operational import PostgreSQLOperationalAdapter
from .validation_discovery import PostgreSQLValidationDiscoveryAdapter


def build_postgresql_validation_discovery(
    *, descriptor_key: str, descriptor_version: str
) -> PostgreSQLValidationDiscoveryAdapter:
    if descriptor_key != "postgresql" or not descriptor_version:
        raise LookupError("exact PostgreSQL adapter descriptor is required")
    return PostgreSQLValidationDiscoveryAdapter()


def build_operational_postgresql_adapter(
    *,
    credential_ref_id: UUID,
    username: str,
    password_file: Path,
    descriptor_version: str = "1.0.0",
    descriptor_checksum: str = "e" * 64,
    connect: Callable[..., psycopg.Connection[Any]] = psycopg.connect,
) -> PostgreSQLOperationalAdapter:
    """Build the exact PostgreSQL adapter with file-backed reference resolution."""
    resolver = FileCredentialResolver(
        reference_id=credential_ref_id,
        username=username,
        password_file=password_file,
    )
    return PostgreSQLOperationalAdapter(
        credential_resolver=resolver,
        connect=connect,
        descriptor_version=descriptor_version,
        descriptor_checksum=descriptor_checksum,
    )
