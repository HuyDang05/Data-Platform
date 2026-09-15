"""Deterministic request factories shared by F001 integration tests."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy

TEST_ENVIRONMENT_ID = "f001-test"
TEST_TENANT_ID = "synthetic-tenant"
ALTERNATE_TENANT_ID = "alternate-tenant"


def layer1_headers(
    *,
    tenant_id: str = TEST_TENANT_ID,
    idempotency_key: str | None = None,
) -> dict[str, str]:
    """Build the non-secret request context used by Layer 1 API tests."""
    headers = {
        "Authorization": "Bearer local-test-token",
        "X-Environment-ID": TEST_ENVIRONMENT_ID,
        "X-Tenant-ID": tenant_id,
        "X-Correlation-ID": "33333333-3333-4333-8333-333333333333",
    }
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return headers


def source_registration(
    *,
    name: str = "crm-demo",
    host: str = "crm-db",
    database_name: str = "crm_dev",
    credential_ref: str = "local://crm-demo",
) -> dict[str, object]:
    """Return a fresh valid F001 source-registration document."""
    template: dict[str, object] = {
        "schema_version": "1.0",
        "producer": "contract-test",
        "name": name,
        "description": "Synthetic CRM source",
        "configuration": {
            "schema_version": "1.0",
            "producer": "contract-test",
            "host": host,
            "port": 5432,
            "database_name": database_name,
            "credential_ref": credential_ref,
            "ssl_mode": "disable",
        },
        "scope": {
            "schema_version": "1.0",
            "producer": "contract-test",
            "rules": [
                {
                    "effect": "ALLOW",
                    "schema_pattern": "public",
                    "object_pattern": "*",
                    "object_types": ["TABLE", "VIEW"],
                },
                {
                    "effect": "DENY",
                    "schema_pattern": "public",
                    "object_pattern": "audit_log",
                    "object_types": ["TABLE"],
                },
            ],
        },
    }
    return deepcopy(template)


def pdf_source_registration(
    *,
    name: str = "pdf-demo",
    endpoint_origin: str = "http://minio:9000",
    bucket: str = "f002-documents",
    root_prefix: str = "documents/",
    credential_ref: str = "local://pdf-demo-readonly",
) -> dict[str, object]:
    """Return a fresh valid F002 PDF collection registration document."""
    template: dict[str, object] = {
        "schema_version": "2.0",
        "producer": "contract-test",
        "source_type": "PDF_COLLECTION",
        "name": name,
        "description": "Synthetic F002 PDF collection",
        "configuration": {
            "configuration_kind": "S3_COMPATIBLE_PDF",
            "endpoint_origin": endpoint_origin,
            "bucket": bucket,
            "root_prefix": root_prefix,
            "region": "us-east-1",
            "addressing_style": "path",
            "credential_ref": credential_ref,
        },
        "scope": {
            "scope_kind": "FILE_PATH",
            "candidate_type": "PDF",
            "rules": [
                {"effect": "ALLOW", "path_pattern": "**/*.pdf"},
                {"effect": "DENY", "path_pattern": "private/**"},
            ],
        },
    }
    return deepcopy(template)


def with_overrides(document: Mapping[str, object], **overrides: object) -> dict[str, object]:
    """Copy a request document before applying top-level test overrides."""
    result = deepcopy(dict(document))
    result.update(overrides)
    return result
