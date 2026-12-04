"""Executable checks for the module-first reset boundaries."""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = PROJECT_ROOT / "src" / "data_platform"
_FRAMEWORK_ROOTS = frozenset(
    {
        "alembic",
        "celery",
        "fastapi",
        "psycopg",
        "pydantic",
        "pydantic_settings",
        "redis",
        "sqlalchemy",
        "starlette",
        "uvicorn",
    }
)
_CONTRACT_ORM_ROOTS = frozenset({"sqlalchemy", "psycopg"})
_LAYER2_MODULES = frozenset(
    {
        "m01_processing_workflow",
        "m02_ingestion",
        "m03_document_extraction",
        "m04_cleaning_normalization",
        "m05_entity_resolution",
        "m06_semantic_enrichment",
        "m07_chunking_embedding",
        "m08_quality_review",
    }
)
_LAYER2_DOMAIN_FORBIDDEN_ROOTS = frozenset(
    {
        "alembic",
        "boto3",
        "celery",
        "fastapi",
        "google",
        "googleapiclient",
        "pymongo",
        "sqlalchemy",
        "starlette",
    }
)
_FORBIDDEN_LAYER1_CODE_TERMS = (
    "ProcessingPlan",
    "ProcessingPlanView",
    "CatalogProjection",
    "ClassificationRun",
    "AnnotationProposal",
    "ReviewTask",
    "VerifiedAnnotation",
    "ContextPackage",
    "DocumentChunk",
)
_FORBIDDEN_RUNTIME_TERMS = (
    "/api/v2",
    "/api/v3",
    "/api/v4",
    "/api/v5",
    "/api/v6",
    "/api/v7",
    "SourceType.MCP",
    "PDF_COLLECTION",
    "layer1.asset.published",
)


@dataclass(frozen=True, slots=True, order=True)
class ArchitectureViolation:
    """One stable architecture diagnostic."""

    path: str
    line: int
    rule: str
    evidence: str


def _relative(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def _python_files(paths: Sequence[Path]) -> tuple[Path, ...]:
    files: set[Path] = set()
    for path in paths:
        if path.is_file() and path.suffix == ".py":
            files.add(path.resolve())
        elif path.is_dir():
            files.update(candidate.resolve() for candidate in path.rglob("*.py"))
    return tuple(sorted(files))


def _imports(tree: ast.AST) -> Iterable[tuple[int, str]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.lineno, node.module


def _logical_parts(path: Path, tree: ast.Module) -> tuple[str, ...]:
    try:
        return path.resolve().relative_to(SOURCE_ROOT.resolve()).parts
    except ValueError:
        for node in tree.body:
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if (
                isinstance(target, ast.Name)
                and target.id == "__architecture_module__"
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            ):
                parts = tuple(node.value.value.split("."))
                return parts[1:] if parts and parts[0] == "data_platform" else parts
    return ()


def check_file(path: Path) -> tuple[ArchitectureViolation, ...]:
    """Check one Python file without importing it."""
    relative = _relative(path)
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
    except (OSError, SyntaxError) as error:
        line = error.lineno if isinstance(error, SyntaxError) and error.lineno else 1
        return (ArchitectureViolation(relative, line, "ARCH001_PARSEABLE_SOURCE", "<syntax>"),)

    logical_parts = _logical_parts(path, tree)
    owner = logical_parts[0] if logical_parts else None
    area = logical_parts[1] if len(logical_parts) > 1 else None
    layer1_module = None
    layer2_module = None
    if owner == "layer1_integration" and area in {
        "m01_source_registry",
        "m02_connector_adapters",
        "m03_validation_discovery",
    }:
        layer1_module = area
        area = logical_parts[2] if len(logical_parts) > 2 else None
    if owner == "layer2_processing" and area in _LAYER2_MODULES:
        layer2_module = area
        area = logical_parts[2] if len(logical_parts) > 2 else None
    knowledge_graph = owner == "layer3_storage" and area == "m03_knowledge_graph"
    graph_area = logical_parts[2] if knowledge_graph and len(logical_parts) > 2 else None
    metadata_lineage = owner == "layer3_storage" and area == "m04_metadata_lineage"
    catalog_area = logical_parts[2] if metadata_lineage and len(logical_parts) > 2 else None
    unified_access = owner == "layer4_access" and area == "m01_unified_access"
    unified_area = logical_parts[2] if unified_access and len(logical_parts) > 2 else None
    violations: list[ArchitectureViolation] = []
    for line, imported in _imports(tree):
        root = imported.split(".", 1)[0]
        if owner in {"foundation", "shared"} and imported.startswith("data_platform.layer"):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH002_FOUNDATION_SHARED_INDEPENDENT", imported
                )
            )
        if owner == "layer1_integration" and area == "domain" and root in _FRAMEWORK_ROOTS:
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH003_LAYER1_DOMAIN_FRAMEWORK_FREE", imported
                )
            )
        if (
            owner == "layer2_processing"
            and area == "domain"
            and root in _LAYER2_DOMAIN_FORBIDDEN_ROOTS
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH014_LAYER2_DOMAIN_FRAMEWORK_FREE", imported
                )
            )
        if knowledge_graph and graph_area == "domain" and root in _FRAMEWORK_ROOTS | {"neo4j"}:
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH018_L3_M03_DOMAIN_FRAMEWORK_FREE", imported
                )
            )
        if (
            knowledge_graph
            and imported.startswith("data_platform.layer2_processing.")
            and ".public." not in imported
        ):
            violations.append(
                ArchitectureViolation(relative, line, "ARCH019_L3_M03_PUBLIC_LAYER2_ONLY", imported)
            )
        if knowledge_graph and imported.startswith(
            (
                "data_platform.layer2_processing.m08_quality_review",
                "data_platform.layer3_storage.m01_curated_store.infrastructure",
                "data_platform.layer3_storage.m02_vector_index.infrastructure",
            )
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH020_L3_M03_FORBIDDEN_DEPENDENCY", imported
                )
            )
        if knowledge_graph and root == "neo4j" and graph_area != "infrastructure":
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH021_L3_M03_NEO4J_INFRASTRUCTURE_ONLY", imported
                )
            )
        if metadata_lineage and catalog_area == "domain" and root in _FRAMEWORK_ROOTS:
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH022_L3_M04_DOMAIN_FRAMEWORK_FREE", imported
                )
            )
        if unified_access and unified_area == "domain" and root in _FRAMEWORK_ROOTS:
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH030_L4_M01_DOMAIN_FRAMEWORK_FREE", imported
                )
            )
        if (
            unified_access
            and imported.startswith("data_platform.layer4_access.")
            and not imported.startswith("data_platform.layer4_access.m01_unified_access")
            and ".public." not in imported
        ):
            violations.append(
                ArchitectureViolation(relative, line, "ARCH031_L4_M01_PUBLIC_LAYER4_ONLY", imported)
            )
        if (
            unified_access
            and unified_area == "public"
            and any(
                token in imported
                for token in (
                    ".application",
                    ".infrastructure",
                    ".transport",
                )
            )
        ):
            violations.append(
                ArchitectureViolation(relative, line, "ARCH032_L4_M01_PUBLIC_INDEPENDENT", imported)
            )
        if (
            unified_access
            and unified_area in {"application", "ports"}
            and imported.startswith("data_platform.layer4_access.m01_unified_access.infrastructure")
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH033_L4_M01_APPLICATION_PORTS_INDEPENDENT", imported
                )
            )
        if (
            metadata_lineage
            and imported.startswith("data_platform.layer2_processing.")
            and ".public." not in imported
        ):
            violations.append(
                ArchitectureViolation(relative, line, "ARCH023_L3_M04_PUBLIC_LAYER2_ONLY", imported)
            )
        if metadata_lineage and imported.startswith(
            (
                "data_platform.layer3_storage.m01_curated_store.infrastructure",
                "data_platform.layer3_storage.m02_vector_index.infrastructure",
                "data_platform.layer3_storage.m03_knowledge_graph.infrastructure",
            )
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH024_L3_M04_NO_OWNER_INFRASTRUCTURE_IMPORT", imported
                )
            )
        if (
            owner == "layer1_integration"
            and area == "application"
            and imported.startswith(
                (
                    "data_platform.layer1_integration.m01_source_registry.infrastructure",
                    "data_platform.layer1_integration.m01_source_registry.api",
                )
            )
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH010_APPLICATION_DEPENDENCY_DIRECTION", imported
                )
            )
        if (
            owner == "layer1_integration"
            and area == "infrastructure"
            and imported.startswith("data_platform.layer1_integration.m01_source_registry.api")
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH011_INFRASTRUCTURE_DEPENDENCY_DIRECTION", imported
                )
            )
        if (
            owner == "layer1_integration"
            and layer1_module == "m01_source_registry"
            and imported.startswith("data_platform.layer1_integration.")
            and not imported.startswith(
                (
                    "data_platform.layer1_integration.m01_source_registry.",
                    "data_platform.layer1_integration.contracts.",
                    "data_platform.layer1_integration.m03_validation_discovery.contracts.",
                )
            )
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH012_LAYER1_MODULE_INTERNAL_IMPORT", imported
                )
            )
        if owner == "layer1_integration" and imported.startswith(
            "data_platform.layer2_processing."
        ):
            allowed = imported.startswith("data_platform.layer2_processing.contracts.")
            if not allowed:
                violations.append(
                    ArchitectureViolation(
                        relative, line, "ARCH004_CROSS_LAYER_INTERNAL_IMPORT", imported
                    )
                )
        if owner == "layer2_processing" and imported.startswith(
            "data_platform.layer1_integration."
        ):
            allowed = imported.startswith("data_platform.layer1_integration.contracts.")
            if not allowed:
                violations.append(
                    ArchitectureViolation(
                        relative, line, "ARCH004_CROSS_LAYER_INTERNAL_IMPORT", imported
                    )
                )
        if (
            owner == "layer2_processing"
            and layer2_module
            and imported.startswith("data_platform.layer2_processing.")
        ):
            imported_parts = imported.split(".")
            target_module = imported_parts[2] if len(imported_parts) > 2 else None
            if target_module in _LAYER2_MODULES and target_module != layer2_module:
                public_import = len(imported_parts) > 3 and imported_parts[3] == "public"
                if not public_import:
                    violations.append(
                        ArchitectureViolation(
                            relative,
                            line,
                            "ARCH015_LAYER2_MODULE_INTERNAL_IMPORT",
                            imported,
                        )
                    )
        if owner == "layer2_processing" and layer2_module:
            own_prefix = f"data_platform.layer2_processing.{layer2_module}."
            forbidden_areas: tuple[str, ...] = ()
            if area == "domain":
                forbidden_areas = (
                    "application",
                    "ports",
                    "infrastructure",
                    "api",
                    "workers",
                    "composition",
                )
            elif area == "application":
                forbidden_areas = ("infrastructure", "api", "workers", "composition")
            elif area == "ports":
                forbidden_areas = (
                    "application",
                    "infrastructure",
                    "api",
                    "workers",
                    "composition",
                )
            if any(imported.startswith(own_prefix + item) for item in forbidden_areas):
                violations.append(
                    ArchitectureViolation(
                        relative, line, "ARCH016_LAYER2_DEPENDENCY_DIRECTION", imported
                    )
                )
        if (
            owner == "layer2_processing"
            and area == "contracts"
            and any(
                imported.startswith(f"data_platform.layer2_processing.{item}.")
                for item in _LAYER2_MODULES
            )
        ):
            violations.append(
                ArchitectureViolation(
                    relative, line, "ARCH017_LAYER2_CONTRACT_OWNS_NO_BUSINESS_MODULE", imported
                )
            )
        if area == "contracts" and root in _CONTRACT_ORM_ROOTS:
            violations.append(
                ArchitectureViolation(relative, line, "ARCH008_CONTRACTS_HAVE_NO_ORM", imported)
            )

    if owner == "layer1_integration":
        for term in _FORBIDDEN_LAYER1_CODE_TERMS:
            for index, line_text in enumerate(source.splitlines(), start=1):
                if term in line_text:
                    violations.append(
                        ArchitectureViolation(
                            relative, index, "ARCH005_LAYER1_SCOPE_EXCLUSION", term
                        )
                    )
        if (
            layer1_module == "m03_validation_discovery"
            and area == "infrastructure"
            and path.name == "models.py"
        ):
            for index, line_text in enumerate(source.splitlines(), start=1):
                if "__tablename__" in line_text and '"m03_' not in line_text:
                    violations.append(
                        ArchitectureViolation(
                            relative,
                            index,
                            "ARCH013_M03_TABLE_OWNERSHIP",
                            line_text.strip(),
                        )
                    )
    if area == "contracts" and owner is not None:
        contract_root = SOURCE_ROOT / owner
        if layer1_module is not None:
            contract_root = contract_root / layer1_module
        parts = path.resolve().relative_to((contract_root / "contracts").resolve()).parts
        if len(parts) > 1 and not parts[0].startswith("v"):
            violations.append(
                ArchitectureViolation(relative, 1, "ARCH007_VERSIONED_CONTRACTS", parts[0])
            )
    return tuple(sorted(violations))


def _runtime_text_violations() -> tuple[ArchitectureViolation, ...]:
    roots = (
        PROJECT_ROOT / "src" / "data_platform",
        PROJECT_ROOT / "src" / "scripts",
    )
    violations: list[ArchitectureViolation] = []
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(candidate for candidate in root.rglob("*") if candidate.is_file()):
            if path.resolve() == Path(__file__).resolve():
                continue
            if path.suffix.lower() not in {".py", ".yml", ".yaml", ".toml", ".ini"}:
                continue
            try:
                source = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for index, line in enumerate(source.splitlines(), start=1):
                for term in _FORBIDDEN_RUNTIME_TERMS:
                    found = (
                        re.search(r"\bSourceType\.MCP\b", line) is not None
                        if term == "SourceType.MCP"
                        else term in line
                    )
                    if found:
                        violations.append(
                            ArchitectureViolation(
                                _relative(path), index, "ARCH009_NO_LEGACY_RUNTIME_TERM", term
                            )
                        )
    return tuple(violations)


def check_paths(paths: Sequence[Path]) -> tuple[ArchitectureViolation, ...]:
    """Check source files and repository runtime configuration deterministically."""
    violations: list[ArchitectureViolation] = []
    for path in _python_files(paths):
        violations.extend(check_file(path))
    if any(path.resolve() == SOURCE_ROOT.resolve() for path in paths):
        violations.extend(_runtime_text_violations())
        expected = {
            "m01_curated_store",
            "m02_vector_index",
            "m03_knowledge_graph",
            "m04_metadata_lineage",
        }
        discovered = {
            path.name
            for path in (SOURCE_ROOT / "layer3_storage").iterdir()
            if path.is_dir() and (path / "domain").is_dir()
        }
        if discovered != expected:
            violations.append(
                ArchitectureViolation(
                    "src/data_platform/layer3_storage",
                    1,
                    "ARCH025_EXACTLY_FOUR_LAYER3_MODULES",
                    ",".join(sorted(discovered)),
                )
            )
    return tuple(sorted(set(violations)))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, default=[SOURCE_ROOT])
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    paths = tuple(arguments.paths) or (SOURCE_ROOT,)
    violations = check_paths(paths)
    if arguments.json:
        print(json.dumps({"ok": not violations, "violations": [asdict(v) for v in violations]}))
    elif violations:
        for violation in violations:
            print(f"{violation.path}:{violation.line}: {violation.rule}: {violation.evidence}")
    else:
        print("Architecture checks passed")
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
