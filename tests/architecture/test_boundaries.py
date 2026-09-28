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
        (
            "layers/forbidden_layer2_layer1_application.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.layer1.application.use_cases",
                ),
            ),
        ),
        (
            "layers/forbidden_layer2_layer1_domain.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.layer1.domain.processing_plan",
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
        for number in range(3, 6)
        if (path := Path(f"src/data_platform/layer{number}")).exists()
    )

    assert violations == ()
    assert future_layers == ()
    assert Path("src/data_platform/layer2").is_dir()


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
    Path("src/data_platform/layer1/infrastructure/llm"),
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


_F005_FRAMEWORKS = frozenset({"httpx", "fastapi", "sqlalchemy", "langchain", "langgraph", "openai"})
_F005_LLM_ADAPTERS = frozenset(
    {
        Path("src/data_platform/layer1/infrastructure/llm/openai_compatible.py"),
        Path("src/data_platform/layer1/infrastructure/llm/fake.py"),
        Path("src/data_platform/layer1/infrastructure/llm/disabled.py"),
    }
)
_F005_TOOL_TOKENS = (
    "tools/call",
    "tool_choice",
    "langchain",
    "langgraph",
    "read_only_allowlist",
)
_F005_CLASSIFICATION_PATHS = (
    Path("src/data_platform/layer1/domain"),
    Path("src/data_platform/layer1/application/use_cases"),
    Path("src/data_platform/layer1/application/ports"),
    Path("src/data_platform/layer1/contracts/v5"),
    Path("src/data_platform/layer1/infrastructure/llm"),
    Path("src/data_platform/layer1/workers/classify_asset_task.py"),
)


def _f005_python_files() -> tuple[Path, ...]:
    files: list[Path] = []
    for root in _F005_CLASSIFICATION_PATHS:
        if root.is_file():
            files.append(root)
            continue
        files.extend(root.rglob("*.py"))
    return tuple(files)


@pytest.mark.architecture
def test_f005_domain_stays_free_of_httpx_fastapi_sqlalchemy_and_langchain() -> None:
    for path in Path("src/data_platform/layer1/domain").rglob("*.py"):
        imported = _top_level_imports(path)
        assert imported.isdisjoint(_F005_FRAMEWORKS), path


@pytest.mark.architecture
def test_f005_application_does_not_import_llm_http_clients() -> None:
    for path in Path("src/data_platform/layer1/application").rglob("*.py"):
        imported = _top_level_imports(path)
        assert imported.isdisjoint({"httpx", "openai", "langchain", "langgraph"}), path
        text = path.read_text(encoding="utf-8")
        assert "OpenAiCompatibleLlmClassifier" not in text
        assert "FakeStructuredLlmClassifier" not in text


@pytest.mark.architecture
def test_f005_httpx_llm_adapter_is_behind_the_classifier_port() -> None:
    httpx_importers = [
        path
        for path in Path("src/data_platform").rglob("*.py")
        if "httpx" in _top_level_imports(path) and "llm" in path.as_posix()
    ]
    assert httpx_importers == [
        Path("src/data_platform/layer1/infrastructure/llm/openai_compatible.py")
    ]
    bootstrap = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")
    assert "LlmClassifier" in bootstrap
    assert "FakeStructuredLlmClassifier" in bootstrap


@pytest.mark.architecture
def test_f005_classification_path_has_no_tool_allowlist() -> None:
    for path in _f005_python_files():
        if path.name == "tool_policy.py":
            continue
        text = path.read_text(encoding="utf-8")
        assert all(token not in text for token in _F005_TOOL_TOKENS), path
    llm_dir = {path for path in Path("src/data_platform/layer1/infrastructure/llm").glob("*.py")}
    assert llm_dir >= _F005_LLM_ADAPTERS


_F006_FRAMEWORKS = frozenset({"fastapi", "sqlalchemy", "httpx"})
_F006_LLM_SDKS = frozenset({"openai", "langchain", "langgraph", "anthropic", "httpx"})
_F006_CATALOG_TOKENS = ("OpenMetadata", "openmetadata", "ProcessingPlan")
_F006_RETRIEVE_TOKENS = ("RetrieveContext", "retrieve_context", "ExecuteClassification")
_F006_DOMAIN_PATHS = (
    Path("src/data_platform/layer1/domain/eligibility.py"),
    *Path("src/data_platform/layer1/domain").glob("review_*.py"),
)
_F006_APPLICATION_PATHS = (
    *Path("src/data_platform/layer1/application/use_cases").glob("*review*.py"),
    Path("src/data_platform/layer1/application/use_cases/get_decision_package.py"),
    Path("src/data_platform/layer1/application/use_cases/inspect_review_freshness.py"),
    *Path("src/data_platform/layer1/application/ports").glob("review*.py"),
)
_F006_SURFACE_PATHS = (
    Path("src/data_platform/layer1/api/v6"),
    Path("src/data_platform/layer1/contracts/v6"),
    Path("src/data_platform/layer1/infrastructure/review"),
)
_F006_DECIDE_PATHS = (
    Path("src/data_platform/layer1/application/use_cases/submit_review_decision.py"),
    Path("src/data_platform/layer1/application/use_cases/get_decision_package.py"),
)


def _f006_python_files() -> tuple[Path, ...]:
    files: list[Path] = [*_F006_DOMAIN_PATHS, *_F006_APPLICATION_PATHS]
    for root in _F006_SURFACE_PATHS:
        files.extend(root.rglob("*.py"))
    return tuple(path for path in files if path.is_file())


@pytest.mark.architecture
def test_f006_domain_stays_free_of_fastapi_sqlalchemy_and_http_clients() -> None:
    for path in _F006_DOMAIN_PATHS:
        imported = _top_level_imports(path)
        assert imported.isdisjoint(_F006_FRAMEWORKS), path


@pytest.mark.architecture
def test_f006_does_not_import_openmetadata_or_llm_sdks() -> None:
    for path in _f006_python_files():
        imported = _top_level_imports(path)
        assert imported.isdisjoint(_F006_LLM_SDKS), path
        text = path.read_text(encoding="utf-8")
        assert all(token not in text for token in _F006_CATALOG_TOKENS), path


@pytest.mark.architecture
def test_f006_decide_path_does_not_call_retrieve() -> None:
    for path in _F006_DECIDE_PATHS:
        text = path.read_text(encoding="utf-8")
        assert all(token not in text for token in _F006_RETRIEVE_TOKENS), path


_F007_FRAMEWORKS = frozenset({"fastapi", "sqlalchemy", "httpx", "celery"})
_F007_OM_SDK = frozenset(
    {
        "metadata",
        "openmetadata",
        "openmetadata_ingestion",
        "collate_data",
        "metadata_ingestion",
    }
)
_F007_DOMAIN_PATHS = (
    Path("src/data_platform/layer1/domain/catalog_projection.py"),
    Path("src/data_platform/layer1/domain/catalog_errors.py"),
    Path("src/data_platform/layer1/domain/processing_plan.py"),
    Path("src/data_platform/layer1/domain/publication.py"),
    Path("src/data_platform/layer1/domain/publication_eligibility.py"),
    Path("src/data_platform/layer1/domain/publication_events.py"),
    Path("src/data_platform/layer1/domain/publication_outbox.py"),
    Path("src/data_platform/layer1/domain/publication_states.py"),
)
_F007_SURFACE_PATHS = (
    Path("src/data_platform/layer1/application/use_cases"),
    Path("src/data_platform/layer1/api/v7"),
    Path("src/data_platform/layer1/contracts/v7"),
    Path("src/data_platform/layer1/infrastructure/catalog"),
    Path("src/data_platform/layer1/infrastructure/publication"),
    Path("src/data_platform/layer1/workers"),
)


def _f007_python_files() -> tuple[Path, ...]:
    files: list[Path] = [*_F007_DOMAIN_PATHS]
    for root in _F007_SURFACE_PATHS:
        if root.is_file():
            files.append(root)
            continue
        files.extend(
            path
            for path in root.rglob("*.py")
            if "publication" in path.name
            or "processing_plan" in path.name
            or "catalog" in path.as_posix()
            or path.parent.name in {"v7", "catalog", "publication"}
            or path.name in {"catalog_publish_task.py", "openmetadata_rest.py", "fake.py"}
        )
    return tuple(path for path in files if path.is_file())


@pytest.mark.architecture
def test_f007_domain_stays_free_of_fastapi_sqlalchemy_httpx_and_celery() -> None:
    for path in Path("src/data_platform/layer1/domain").rglob("*.py"):
        imported = _top_level_imports(path)
        assert imported.isdisjoint(_F007_FRAMEWORKS), path


@pytest.mark.architecture
def test_f007_does_not_import_openmetadata_sdk_or_layer2() -> None:
    for path in _f007_python_files():
        imported = _top_level_imports(path)
        assert imported.isdisjoint(_F007_OM_SDK), path
        text = path.read_text(encoding="utf-8")
        assert "data_platform.layer2" not in text
        assert "from data_platform.layer2" not in text
        assert "import data_platform.layer2" not in text
