"""Executable dependency-boundary tests for Foundation and Layer 1."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

from data_platform.foundation import contracts as foundation_contracts
from data_platform.shared import contracts as shared_contracts

FIXTURES = Path("tests/architecture/fixtures")


@pytest.mark.architecture
@pytest.mark.parametrize(
    ("fixture", "expected"),
    [
        ("foundation/allowed_dependency.py", ()),
        (
            "foundation/forbidden_reverse.py",
            (
                (
                    "ARCH004_FOUNDATION_DEPENDENCY_DIRECTION",
                    "data_platform.foundation.infrastructure.db.session",
                ),
            ),
        ),
        (
            "foundation/forbidden_framework.py",
            (("ARCH002_FRAMEWORK_FREE_CORE", "sqlalchemy"),),
        ),
        (
            "layer1/forbidden_framework.py",
            (("ARCH002_FRAMEWORK_FREE_CORE", "sqlalchemy"),),
        ),
        (
            "layer1/forbidden_foundation.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.foundation.infrastructure.db",
                ),
            ),
        ),
        ("layers/allowed_public_contract.py", ()),
        (
            "layers/forbidden_internal_import.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.layer1.infrastructure.repositories",
                ),
            ),
        ),
    ],
)
def test_boundary_fixture_reports_exact_rule_and_import(
    fixture: str, expected: tuple[tuple[str, str], ...]
) -> None:
    path = FIXTURES / fixture
    violations = check_file(path)

    assert tuple((item.rule, item.imported_module) for item in violations) == expected
    assert all(item.path == path.as_posix() for item in violations)


@pytest.mark.architecture
def test_current_source_obeys_boundaries_without_unplanned_future_layer_placeholders() -> None:
    violations = check_paths((Path("src/data_platform"),))
    future_layers = tuple(
        path
        for number in range(2, 6)
        if (path := Path(f"src/data_platform/layer{number}")).exists()
    )

    assert violations == ()
    assert future_layers == ()


@pytest.mark.architecture
def test_relative_import_cannot_bypass_cross_layer_boundary(tmp_path: Path) -> None:
    consumer = tmp_path / "src/data_platform/layer2/application/consumer.py"
    consumer.parent.mkdir(parents=True)
    consumer.write_text(
        "from ...layer1.infrastructure import repository\n",
        encoding="utf-8",
    )

    violations = check_file(consumer, project_root=tmp_path)

    assert [(item.rule, item.imported_module) for item in violations] == [
        (
            "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
            "data_platform.layer1.infrastructure",
        )
    ]


@pytest.mark.architecture
def test_contract_packages_export_only_stable_public_types() -> None:
    assert set(foundation_contracts.__all__) == {
        "API_PRODUCER",
        "ApplicationBuild",
        "CONTRACT_VERSION",
        "DependencyCheck",
        "HealthChecks",
        "HealthObservation",
        "HealthScope",
        "IdempotencyKey",
        "SmokeFailure",
        "SmokePayload",
        "SmokeResult",
        "SmokeRunRequest",
        "SmokeRunResponse",
        "SmokeTaskMessageV1",
        "WORKER_PRODUCER",
    }
    assert set(shared_contracts.__all__) == {
        "AccessContext",
        "ApplicationBuildContract",
        "ErrorEnvelope",
        "RequestContext",
    }
    forbidden = {"Base", "Celery", "DatabaseRuntime", "SmokeRun", "SqlSmokeRepository"}
    assert forbidden.isdisjoint(foundation_contracts.__all__)
    assert forbidden.isdisjoint(shared_contracts.__all__)


@pytest.mark.architecture
def test_f002_object_store_adapter_stays_behind_infrastructure_boundary() -> None:
    production = Path("src/data_platform/layer1")
    imports: list[Path] = []
    for path in production.rglob("*.py"):
        if "DirectObjectStoreConnector" in path.read_text(encoding="utf-8"):
            imports.append(path)

    assert set(imports) == {
        Path("src/data_platform/layer1/infrastructure/object_store/connector.py"),
        Path("src/data_platform/layer1/infrastructure/object_store/content.py"),
    }


@pytest.mark.architecture
def test_f002_pypdf_dependency_is_isolated_to_pdf_infrastructure_adapter() -> None:
    importers: list[Path] = []
    for path in Path("src/data_platform").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        if any(
            isinstance(node, (ast.Import, ast.ImportFrom))
            and (
                (isinstance(node, ast.ImportFrom) and (node.module or "").startswith("pypdf"))
                or (
                    isinstance(node, ast.Import)
                    and any(alias.name.startswith("pypdf") for alias in node.names)
                )
            )
            for node in ast.walk(tree)
        ):
            importers.append(path)

    assert set(importers) == {
        Path("src/data_platform/layer1/infrastructure/object_store/pdf.py"),
        Path("src/data_platform/layer1/infrastructure/parsers/pdf.py"),
    }


@pytest.mark.architecture
def test_f002_source_type_adapters_are_registered_only_at_composition_root() -> None:
    bootstrap = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")

    assert "ConnectorRegistry(" in bootstrap
    assert "CredentialResolverRegistry(" in bootstrap
    assert "SourceType.POSTGRESQL" in bootstrap
    assert "SourceType.PDF_COLLECTION" in bootstrap
    application_sources = "\n".join(
        path.read_text(encoding="utf-8")
        for path in Path("src/data_platform/layer1/application").rglob("*.py")
    )
    assert "DirectObjectStoreConnector" not in application_sources


_F003_SDK_ROOTS = frozenset({"httpx", "mcp", "yaml", "openapi_spec_validator"})
_F003_INFRA_PREFIXES = (
    Path("src/data_platform/layer1/infrastructure/openapi"),
    Path("src/data_platform/layer1/infrastructure/mcp"),
)
_FORBIDDEN_INVOCATION = (
    "tools/call",
    "resources/read",
    "resources/subscribe",
    "prompts/get",
    "prompts/expand",
)


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".", 1)[0])
    return names


@pytest.mark.architecture
def test_f003_openapi_and_mcp_sdks_stay_in_infrastructure() -> None:
    offenders: list[Path] = []
    for path in Path("src/data_platform").rglob("*.py"):
        imported = _top_level_imports(path)
        if imported.isdisjoint(_F003_SDK_ROOTS):
            continue
        if any(path.is_relative_to(prefix) for prefix in _F003_INFRA_PREFIXES):
            continue
        offenders.append(path)
    assert offenders == []


@pytest.mark.architecture
def test_f003_connectors_are_composition_root_only_outside_infrastructure() -> None:
    bootstrap = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")
    application_sources = "\n".join(
        path.read_text(encoding="utf-8")
        for path in Path("src/data_platform/layer1/application").rglob("*.py")
    )
    domain_sources = "\n".join(
        path.read_text(encoding="utf-8")
        for path in Path("src/data_platform/layer1/domain").rglob("*.py")
    )
    assert "DirectOpenApiConnector" in bootstrap
    assert "DirectMcpConnector" in bootstrap
    assert "SourceType.REST_API" in bootstrap
    assert "SourceType.MCP" in bootstrap
    assert "DirectOpenApiConnector" not in application_sources
    assert "DirectMcpConnector" not in application_sources
    assert "DirectOpenApiConnector" not in domain_sources
    assert "DirectMcpConnector" not in domain_sources


@pytest.mark.architecture
def test_f003_application_has_no_invocation_or_resource_read_port() -> None:
    for path in (
        *Path("src/data_platform/layer1/application").rglob("*.py"),
        *Path("src/data_platform/layer1/domain").rglob("*.py"),
        *Path("src/data_platform/layer1/contracts").rglob("*.py"),
    ):
        text = path.read_text(encoding="utf-8")
        assert all(token not in text for token in _FORBIDDEN_INVOCATION)


_F004_PARSER_SDKS = frozenset({"pypdf", "docx"})
_F004_PARSER_PREFIXES = (Path("src/data_platform/layer1/infrastructure/parsers"),)
_F004_LLM_CLIENTS = frozenset(
    {
        "openai",
        "anthropic",
        "langchain",
        "llama_index",
        "litellm",
        "cohere",
        "huggingface_hub",
        "vertexai",
    }
)
_F004_CLASSIFICATION_TOKENS = (
    "ClassificationPort",
    "ClassificationProposal",
    "proposed_domain",
    "proposed_purpose",
    "semantic_classification",
)


@pytest.mark.architecture
def test_f004_parser_sdks_stay_in_infrastructure() -> None:
    offenders: list[Path] = []
    for path in Path("src/data_platform").rglob("*.py"):
        imported = _top_level_imports(path)
        if imported.isdisjoint(_F004_PARSER_SDKS):
            continue
        if any(path.is_relative_to(prefix) for prefix in _F004_PARSER_PREFIXES):
            continue
        if path == Path("src/data_platform/layer1/infrastructure/object_store/pdf.py"):
            continue
        offenders.append(path)
    assert offenders == []


@pytest.mark.architecture
def test_f004_domain_has_no_parser_sdk_or_llm_client() -> None:
    for path in (
        *Path("src/data_platform/layer1/domain").rglob("*.py"),
        *Path("src/data_platform/layer1/application").rglob("*.py"),
        *Path("src/data_platform/layer1/contracts").rglob("*.py"),
    ):
        imported = _top_level_imports(path)
        assert imported.isdisjoint(_F004_PARSER_SDKS | _F004_LLM_CLIENTS)
        text = path.read_text(encoding="utf-8")
        assert all(token not in text for token in _F004_CLASSIFICATION_TOKENS)


@pytest.mark.architecture
def test_f004_fts_write_stays_in_infrastructure() -> None:
    offenders = [
        path
        for path in Path("src/data_platform/layer1").rglob("*.py")
        if "to_tsvector" in path.read_text(encoding="utf-8")
        and path != Path("src/data_platform/layer1/infrastructure/db/repository.py")
    ]
    assert offenders == []
