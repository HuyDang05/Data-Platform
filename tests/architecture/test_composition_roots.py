"""Find infrastructure construction outside the declared composition roots."""

import ast
import os
from pathlib import Path

import pytest
from tests.reporting.catalog import ROOT, write_csv

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.tc("TC-ARC-002"),
    pytest.mark.req("NFR-05"),
]


ROOT_FILES = {"bootstrap.py", "bootstrap_layer2.py", "composition.py"}


def is_composition_root(path: Path) -> bool:
    """Process roots, layer ``wiring/`` packages and one ``composition.py`` per module."""
    return path.name in ROOT_FILES or "wiring" in path.parts


def test_infrastructure_adapters_are_only_constructed_at_composition_roots() -> None:
    source = ROOT / "src"
    adapters = set()
    trees = {}
    for path in (source / "data_platform").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        trees[path] = tree
        if "infrastructure" not in path.parts:
            continue
        module = ".".join(path.relative_to(source).with_suffix("").parts)
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and any(
                isinstance(item, ast.FunctionDef)
                and (not item.name.startswith("_") or item.name == "__call__")
                for item in node.body
            ):
                adapters.add(module + "." + node.name)
    findings = []
    for path, tree in trees.items():
        if "infrastructure" in path.parts:
            continue  # An adapter may construct its private implementation helpers.
        imports = {
            alias.asname or alias.name: node.module + "." + alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module and node.level == 0
            for alias in node.names
            if node.module + "." + alias.name in adapters
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                name = imports.get(node.func.id)
                if name:
                    allowed = is_composition_root(path)
                    findings.append(
                        dict(
                            file=path.relative_to(ROOT).as_posix(),
                            line=node.lineno,
                            adapter=name,
                            permitted_by_plan=allowed,
                        )
                    )
    output = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual"))
    write_csv(output / "metrics/composition_roots.csv", findings)
    assert findings, "Adapter constructor inventory unexpectedly empty"
    violations = [item for item in findings if not item["permitted_by_plan"]]
    assert not violations, "Adapter constructed outside a composition root: " + repr(violations)


def test_domain_and_application_code_never_reach_into_a_composition_root() -> None:
    """A module root may be imported by entry points (workers, transport), never by core code."""
    offenders = []
    for path in (ROOT / "src" / "data_platform").rglob("*.py"):
        if not ({"domain", "application"} & set(path.parts)):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            names = (
                [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else [alias.name for alias in node.names]
                if isinstance(node, ast.Import)
                else []
            )
            if any(
                part in {"composition", "wiring", "bootstrap", "bootstrap_layer2"}
                for name in names
                for part in name.split(".")
            ):
                offenders.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
    assert not offenders, offenders
