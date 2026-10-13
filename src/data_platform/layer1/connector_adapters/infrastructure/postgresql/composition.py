"""Module-local exact descriptor binding for the PostgreSQL M02 adapter."""

from __future__ import annotations

from .validation_discovery import PostgreSQLValidationDiscoveryAdapter


def build_postgresql_validation_discovery(
    *, descriptor_key: str, descriptor_version: str
) -> PostgreSQLValidationDiscoveryAdapter:
    if descriptor_key != "postgresql" or not descriptor_version:
        raise LookupError("exact PostgreSQL adapter descriptor is required")
    return PostgreSQLValidationDiscoveryAdapter()
