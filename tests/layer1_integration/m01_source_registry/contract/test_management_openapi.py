"""Management OpenAPI behavior owned by L1-M01."""

from pathlib import Path

from data_platform.layer1_integration.m01_source_registry.composition import (
    create_source_registry_app,
)


def test_candidate_declares_reviewed_version_and_operations() -> None:
    document = Path("specs/l1-m01-source-registry/contracts/openapi-management-v1.yaml").read_text(
        encoding="utf-8"
    )
    assert "version: 1.0.0" in document
    assert "version: 1.0.0-draft" not in document
    for operation in (
        "registerSource",
        "listSources",
        "publishConfigVersion",
        "disableSource",
        "archiveSource",
    ):
        assert f"operationId: {operation}" in document


def test_module_app_exposes_only_api_v1_source_routes() -> None:
    app = create_source_registry_app(None)  # type: ignore[arg-type]
    paths = set(app.openapi()["paths"])
    assert paths
    assert all(path.startswith("/api/v1/sources") for path in paths)
