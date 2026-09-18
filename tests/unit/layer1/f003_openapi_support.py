"""Shared builders for F003 OpenAPI unit tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.domain.scope import (
    CapabilityDiscoveryScope,
    CapabilityScopeRule,
    ScopeEffect,
    ScopeKind,
)
from data_platform.layer1.domain.source import (
    OpenApiSourceConfiguration,
    ProtocolSourceConfiguration,
)
from data_platform.layer1.infrastructure.openapi.connector import DirectOpenApiConnector
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
DEADLINE = datetime(2026, 9, 18, 8, 2, tzinfo=UTC)


def openapi_configuration(
    reference: str = "fixture://f003/openapi/v1/openapi.yaml",
    *,
    kind: str = "MANAGED_OBJECT",
    allowed_origins: tuple[str, ...] = ("https://fixtures.data-platform.local",),
) -> ProtocolSourceConfiguration:
    return OpenApiSourceConfiguration(
        profile="3.1.1",
        document_reference_kind=kind,
        document_reference=reference,
        service_base_url_override=None,
        credential_ref=None,
        allowed_origins=allowed_origins,
        allow_relative=True,
        max_document_bytes=5_242_880,
        max_total_bytes=26_214_400,
        max_documents=20,
        max_reference_depth=32,
    ).to_protocol(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        created_by="tester",
        created_at=NOW,
    )


def api_scope() -> CapabilityDiscoveryScope:
    return CapabilityDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        scope_kind=ScopeKind.API_OPERATION,
        rules=(
            CapabilityScopeRule(effect=ScopeEffect.ALLOW, path_pattern="/**"),
            CapabilityScopeRule(effect=ScopeEffect.DENY, path_pattern="/admin/**"),
        ),
        created_by="tester",
        created_at=NOW,
    )


def connector() -> tuple[DirectOpenApiConnector, CountingMetadataDocumentFetcher]:
    fetcher = CountingMetadataDocumentFetcher()
    return DirectOpenApiConnector(FixedClock(NOW), fetcher), fetcher


ANONYMOUS = ResolvedHttpCredential()
