"""Detect contract drift without loading application configuration or real services."""

import json
import os
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml
from fastapi import FastAPI
from scripts.sync_management_openapi import HANDLER_REQUIRED

from data_platform.layer4_access.m01_unified_access.transport.rest import (
    create_unified_access_router,
)
from data_platform.layer5_management.m01_management_gateway.api import create_management_router


@pytest.mark.tc("TC-ARC-004")
@pytest.mark.req("NFR-05")
@pytest.mark.parametrize(
    ("router", "contract"),
    [
        (
            create_management_router,
            "specs/l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml",
        ),
        (
            create_unified_access_router,
            "specs/l4-m01-unified-access/contracts/openapi-knowledge-v1.yaml",
        ),
    ],
)
def test_generated_api_route_and_parameter_sets_match_documented_contract(
    router: Callable, contract: str
) -> None:
    app = FastAPI()
    app.include_router(router())
    actual = app.openapi()["paths"]
    expected = yaml.safe_load(Path(contract).read_text(encoding="utf-8"))["paths"]
    methods = {"get", "post", "put", "patch", "delete", "head", "options"}

    def operations(paths: dict) -> dict:
        return {
            (path, method): spec
            for path, value in paths.items()
            for method, spec in value.items()
            if method in methods
        }

    a, e = operations(actual), operations(expected)
    extra, missing = sorted(set(a) - set(e)), sorted(set(e) - set(a))
    params, explained = [], []
    for key in sorted(set(a) & set(e)):

        def project(spec: dict, stricter: frozenset[str] = frozenset()) -> set:
            return {
                (p["in"], p["name"], p.get("required", False) or p["name"] in stricter)
                for p in spec.get("parameters", [])
            }

        stricter = frozenset(HANDLER_REQUIRED.get(key, set()))
        if stricter and project(a[key]) != project(e[key]):
            explained.append(
                {"route": key, "reason": "handler rejects blank " + ", ".join(sorted(stricter))}
            )
        if project(a[key], stricter) != project(e[key]):
            params.append(
                {
                    "route": key,
                    "actual": sorted(project(a[key])),
                    "expected": sorted(project(e[key])),
                }
            )
    report = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    report.mkdir(parents=True, exist_ok=True)
    (report / (Path(contract).stem + "-diff.json")).write_text(
        json.dumps(
            {"extra": extra, "missing": missing, "parameters": params, "explained": explained},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    assert not (extra or missing or params), {
        "extra_operations": extra,
        "missing_operations": missing,
        "parameter_differences": params,
    }
