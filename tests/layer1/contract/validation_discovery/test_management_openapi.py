"""Static verification for the DRAFT M03 OpenAPI document."""

from pathlib import Path

import pytest

OPENAPI = (
    Path(__file__).resolve().parents[4]
    / "specs"
    / "003-l1-m03-validation-discovery"
    / "contracts"
    / "openapi-management-v1.yaml"
)

OPERATIONS = {
    "requestValidation",
    "getValidationRun",
    "cancelValidationRun",
    "requestDiscovery",
    "getDiscoveryRun",
    "cancelDiscoveryRun",
    "resumeDiscoveryRun",
    "publishManifestCandidate",
    "getCurrentManifest",
    "listManifestHistory",
    "getObservedHealth",
    "getReadReferenceStatus",
    "resolveReadReference",
    "renewReadReference",
}


@pytest.mark.contract
def test_openapi_surface_and_local_references_are_complete() -> None:
    document = OPENAPI.read_text(encoding="utf-8")
    assert "openapi: 3.1.0" in document
    assert "version: 1.0.0" in document
    assert "application/problem+json" in document
    assert "Idempotency-Key" in document
    assert "Location:" in document
    actual = {
        line.split(":", 1)[1].strip() for line in document.splitlines() if "operationId:" in line
    }
    assert actual == OPERATIONS
    for reference in (
        "validation-result-v1.schema.json",
        "discovery-result-v1.schema.json",
        "source-manifest-v1.schema.json",
        "observed-health-v1.schema.json",
        "connector-read-reference-v1.schema.json",
        "problem-details-v2.schema.json",
    ):
        assert f"./{reference}" in document
        assert (OPENAPI.parent / reference).is_file()


@pytest.mark.contract
def test_openapi_has_no_secret_response_fields() -> None:
    document = OPENAPI.read_text(encoding="utf-8").lower()
    for forbidden in ("password:", "secret_value:", "access_token:", "private_key:"):
        assert forbidden not in document
