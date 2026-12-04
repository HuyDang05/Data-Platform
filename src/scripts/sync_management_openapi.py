"""Bring the L5-M01 OpenAPI contract in line with the as-built management router.

Hand-written operations and component schemas are kept (frontend contract tests depend on them).
Operations the router serves but the document lacks are added from ``app.openapi()`` together
with the component schemas they reference; documented operations the router no longer serves are
removed. Parameters of kept operations follow the router, except where the handler enforces a
stricter rule than FastAPI can express (see ``HANDLER_REQUIRED``). Run again after route changes:

    uv run python src/scripts/sync_management_openapi.py [--check]
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]
from fastapi import FastAPI

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from data_platform.layer5_management.m01_management_gateway.api import (  # noqa: E402
    create_management_router,
)

CONTRACT = ROOT / "specs/l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml"
METHODS = ("get", "post", "put", "patch", "delete")
PREFIX = "/api/management/v1"
#: Headers the handler rejects when blank with a typed problem (422), although the FastAPI
#: signature keeps a default so the client receives that problem instead of a generic error.
HANDLER_REQUIRED = {(PREFIX + "/sources", "post"): {"Idempotency-Key"}}
#: Path parameters whose values the handler restricts to a closed set.
PATH_ENUMS = {
    (PREFIX + "/sources/{source_id}/actions/{kind}", "kind"): ["validate", "discover"],
    (PREFIX + "/candidates/{candidate_id}/actions/{action}", "action"): [
        "approve",
        "reject",
        "request-changes",
        "publish",
    ],
    (PREFIX + "/layer2/runs/{run_id}/actions/{action}", "action"): ["retry", "restart", "cancel"],
}


def generated() -> dict[str, Any]:
    app = FastAPI(title="L5-M01 Management Gateway", version="1.0.0")
    app.include_router(create_management_router())
    return app.openapi()


def references(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        ref = value.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            found.add(ref.rsplit("/", 1)[1])
        for item in value.values():
            found |= references(item)
    elif isinstance(value, list):
        for item in value:
            found |= references(item)
    return found


def merged(document: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(document)
    paths: dict[str, Any] = {}
    needed: set[str] = set()
    for path, item in source["paths"].items():
        for method in METHODS:
            if method not in item:
                continue
            built = item[method]
            kept = document["paths"].get(path, {}).get(method)
            operation = copy.deepcopy(kept) if kept is not None else copy.deepcopy(built)
            parameters = copy.deepcopy(built.get("parameters", []))
            for parameter in parameters:
                if parameter["name"] in HANDLER_REQUIRED.get((path, method), set()):
                    parameter["required"] = True
                    parameter["description"] = "Bắt buộc; thiếu hoặc rỗng trả problem 422."
                values = PATH_ENUMS.get((path, parameter["name"]))
                if values and parameter["in"] == "path":
                    parameter["schema"] = {**parameter.get("schema", {}), "enum": values}

            def shape(items: list[dict[str, Any]]) -> set[tuple[str, str, bool]]:
                return {(p["in"], p["name"], bool(p.get("required"))) for p in items}

            if kept is not None and shape(kept.get("parameters", [])) == shape(parameters):
                pass  # the hand-written parameters already describe the router exactly
            elif parameters:
                operation["parameters"] = parameters
            else:
                operation.pop("parameters", None)
            if kept is None:
                needed |= references(built)
            paths.setdefault(path, {})[method] = operation
    result["paths"] = paths
    schemas = result.setdefault("components", {}).setdefault("schemas", {})
    generated_schemas = source.get("components", {}).get("schemas", {})
    while needed:
        name = needed.pop()
        if name in schemas or name not in generated_schemas:
            continue
        schemas[name] = copy.deepcopy(generated_schemas[name])
        needed |= references(schemas[name])
    result["info"]["version"] = "1.0.0"
    result["info"]["description"] = (
        "As-built contract of the management router. Hand-written operations are refined "
        "documentation; the remaining operations are generated from the router by "
        "src/scripts/sync_management_openapi.py. TC-ARC-004 compares this file with app.openapi()."
    )
    return result


def render(document: dict[str, Any]) -> str:
    return str(yaml.safe_dump(document, sort_keys=False, allow_unicode=True, width=100))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 when the file is stale")
    args = parser.parse_args()
    current = CONTRACT.read_text(encoding="utf-8")
    text = render(merged(yaml.safe_load(current), generated()))
    if args.check:
        return int(text != current)
    CONTRACT.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
