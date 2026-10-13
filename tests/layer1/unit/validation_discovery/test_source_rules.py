import pytest

from data_platform.layer1.validation_discovery.domain.source_rules import RULES, canonicalize


@pytest.mark.unit
def test_exact_six_sources_and_forbidden_provider_content() -> None:
    assert set(RULES) == {
        "POSTGRESQL",
        "MONGODB",
        "S3_COMPATIBLE",
        "GOOGLE_DRIVE",
        "REST_OPENAPI",
        "MCP_SERVER",
    }
    assert canonicalize("POSTGRESQL", "COLUMN", "public.t.id", {"native_type": "int"})
    assert canonicalize("MONGODB", "VIEW", "db.view", {"validator_schema": {}})
    assert canonicalize("S3_COMPATIBLE", "OBJECT", "bucket/key", {"version_id": "1"})[
        "attributes"
    ] == {"version_id": "1"}
    assert canonicalize(
        "GOOGLE_DRIVE", "FILE", "drive/file", {"modified_at": "2026-01-01T00:00:00Z"}
    )
    rest = canonicalize("REST_OPENAPI", "API_OPERATION", "GET /x", {"http_method": "get"})
    assert rest["attributes"]["http_method"] == "GET"
    assert canonicalize("MCP_SERVER", "MCP_RESOURCE", "resource", {"revision": "1"})
    with pytest.raises(ValueError):
        canonicalize("MONGODB", "COLLECTION", "db.c", {"document": {"secret": True}})
    with pytest.raises(ValueError):
        canonicalize("REST_OPENAPI", "API_OPERATION", "GET /x", {"response_body": {}})
    with pytest.raises(ValueError):
        canonicalize("MCP_SERVER", "MCP_TOOL", "tool", {"tool_result": {}})
    with pytest.raises(ValueError):
        canonicalize("UNSUPPORTED", "FILE", "x", {})
    with pytest.raises(ValueError):
        canonicalize("POSTGRESQL", "RELATION", "unqualified", {})
    with pytest.raises(ValueError):
        canonicalize("S3_COMPATIBLE", "OBJECT", "x", {"body": b"secret"})
