from __future__ import annotations

import ast
from pathlib import Path

import data_platform.layer4_access.m02_retrieval_planner.public.v1 as public_v1


def test_public_surface_exports_contracts_only() -> None:
    assert "PlanningRequestV1" in public_v1.__all__
    assert "PlanningDecisionV1" in public_v1.__all__
    assert all("Repository" not in name and "Session" not in name for name in public_v1.__all__)


def test_public_contract_has_no_orm_or_driver_import() -> None:
    root = (
        Path(__file__).resolve().parents[4]
        / "src/data_platform/layer4_access/m02_retrieval_planner/public"
    )
    forbidden = {"sqlalchemy", "psycopg", "neo4j", "pymongo"}
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {
            node.names[0].name.split(".", 1)[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import) and node.names
        }
        imported |= {
            node.module.split(".", 1)[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        }
        assert not (imported & forbidden)
