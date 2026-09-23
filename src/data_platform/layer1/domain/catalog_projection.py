"""Desired catalog projection, tenant-scoped FQN, and F007 fingerprint."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import rfc8785

from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.metadata import CanonicalMetadata, ExternalIdentity
from data_platform.layer1.domain.publication_states import CatalogTrustState

FINGERPRINT_ALGORITHM = "sha256-jcs-f007-v1"
_SECRET_KEYS = frozenset(
    {
        "password",
        "token",
        "api_key",
        "secret",
        "credential",
        "bearer",
        "refresh_token",
        "private_key",
        "secret_ref",
    }
)


@dataclass(frozen=True, slots=True)
class CatalogFingerprint:
    algorithm: str
    value: str

    def __post_init__(self) -> None:
        if self.algorithm != FINGERPRINT_ALGORITHM:
            raise ValueError("unsupported F007 fingerprint algorithm")
        if len(self.value) != 64:
            raise ValueError("fingerprint must be sha256 hex")


def catalog_fqn(*, tenant_id: str, source_id: UUID, schema_name: str, object_name: str) -> str:
    if not tenant_id or not schema_name or not object_name:
        raise ValueError("catalog FQN parts must be non-empty")
    return f"{tenant_id}.{source_id}.{schema_name}.{object_name}"


def _reject_secrets(payload: Mapping[str, Any], *, path: str = "") -> None:
    for key, value in payload.items():
        lowered = str(key).casefold()
        nested = f"{path}.{key}" if path else str(key)
        if lowered in _SECRET_KEYS:
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_PAYLOAD_INVALID,
                "Catalog projection must not contain credentials",
            )
        if isinstance(value, dict):
            _reject_secrets(value, path=nested)
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict):
                    _reject_secrets(item, path=nested)


def fingerprint_projection(payload: Mapping[str, object]) -> CatalogFingerprint:
    _reject_secrets(payload)
    encoded = rfc8785.dumps({str(key): item for key, item in payload.items()})  # type: ignore[misc]
    return CatalogFingerprint(FINGERPRINT_ALGORITHM, hashlib.sha256(encoded).hexdigest())


def assert_no_secret_keys(payload: Mapping[str, Any]) -> None:
    _reject_secrets(payload)


@dataclass(frozen=True, slots=True)
class DesiredCatalogProjection:
    tenant_id: str
    asset_id: UUID
    asset_version: int
    catalog_fqn: str
    asset_type: str
    desired_catalog_version: int
    mapping_version: str
    body: Mapping[str, object]
    fingerprint: CatalogFingerprint

    def __post_init__(self) -> None:
        if self.asset_version < 1:
            raise ValueError("asset_version must be >= 1")
        _reject_secrets(self.body)


def build_projection(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    source_id: UUID,
    schema_name: str,
    object_name: str,
    asset_type: str,
    mapping_version: str,
    body: Mapping[str, object],
    desired_catalog_version: int = 1,
) -> DesiredCatalogProjection:
    identity = catalog_fqn(
        tenant_id=tenant_id,
        source_id=source_id,
        schema_name=schema_name,
        object_name=object_name,
    )
    document = {
        "tenant_id": tenant_id,
        "asset_id": str(asset_id),
        "asset_version": asset_version,
        "catalog_fqn": identity,
        "asset_type": asset_type,
        "desired_catalog_version": desired_catalog_version,
        "mapping_version": mapping_version,
        "body": dict(body),
    }
    return DesiredCatalogProjection(
        tenant_id=tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        catalog_fqn=identity,
        asset_type=asset_type,
        desired_catalog_version=desired_catalog_version,
        mapping_version=mapping_version,
        body=dict(body),
        fingerprint=fingerprint_projection(document),
    )


def projected_trust_state(internal_trust: str) -> str:
    """Catalog must not present STALE/REJECTED as VERIFIED."""
    if internal_trust == CatalogTrustState.VERIFIED.value:
        return CatalogTrustState.VERIFIED.value
    if internal_trust == CatalogTrustState.PROVISIONAL.value:
        return CatalogTrustState.PROVISIONAL.value
    if internal_trust == CatalogTrustState.STALE.value:
        return CatalogTrustState.STALE.value
    if internal_trust == CatalogTrustState.REJECTED.value:
        return CatalogTrustState.REJECTED.value
    if internal_trust == CatalogTrustState.DEPRECATED.value:
        return CatalogTrustState.DEPRECATED.value
    raise PublicationContractError(
        Layer1V7ErrorCode.CATALOG_PAYLOAD_INVALID,
        "Unsupported catalog trust state",
    )


def mapping_key_for_asset_type(asset_type: str) -> str:
    aliases = {
        "PDF_DOCUMENT": "PDF",
        "API_OPERATION": "REST_OPERATION",
    }
    return aliases.get(asset_type, asset_type)


def map_sql_catalog_body(
    *,
    metadata: CanonicalMetadata,
    display_name: str,
    owner: str | None,
    domain: str | None,
    glossary_terms: Sequence[str],
    tags: Sequence[str],
    trust_state: str,
) -> dict[str, object]:
    identity = metadata.identity
    if not isinstance(identity, ExternalIdentity):
        raise PublicationContractError(
            Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED,
            "SQL catalog mapping requires a relational identity",
        )
    return {
        "catalog_kind": "TABLE",
        "database_name": identity.database_name,
        "schema_name": identity.schema_name,
        "object_name": identity.object_name,
        "display_name": display_name,
        "owner": owner,
        "domain": domain,
        "glossary_terms": list(glossary_terms),
        "tags": list(tags),
        "trust_state": projected_trust_state(trust_state),
        "columns": [
            {
                "name": field.name,
                "ordinal_position": field.ordinal_position,
                "canonical_datatype": field.canonical_datatype.value,
                "nullable": field.nullable,
            }
            for field in metadata.fields
        ],
    }
