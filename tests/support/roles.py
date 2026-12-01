"""Extract explicit management role declarations without creating runtime services."""

import ast
from pathlib import Path

from data_platform.layer5_management.m01_management_gateway.api.dependencies import (
    _KNOWLEDGE_ROLES,
    _LAYER3_READ_ROLES,
    _actor,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

ROLES = (
    "VIEWER",
    "OPERATOR",
    "REVIEWER",
    "APPROVER",
    "AUDITOR",
    "DATA_STEWARD",
    "SECURITY_ADMIN",
    "ADMINISTRATOR",
    "PLATFORM_ADMIN",
    "UNKNOWN",
)


def policies() -> list[tuple[str, str, frozenset[str]]]:
    root = Path("src/data_platform/layer5_management/m01_management_gateway/api")
    constants = {"_KNOWLEDGE_ROLES": _KNOWLEDGE_ROLES, "_LAYER3_READ_ROLES": _LAYER3_READ_ROLES}
    result = []
    for path in sorted(root.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            route = next(
                (
                    d
                    for d in node.decorator_list
                    if isinstance(d, ast.Call)
                    and isinstance(d.func, ast.Attribute)
                    and isinstance(d.func.value, ast.Name)
                    and d.func.value.id == "router"
                    and d.args
                    and isinstance(d.args[0], ast.Constant)
                ),
                None,
            )
            if route is None:
                continue
            for call in ast.walk(node):
                if not (
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == "_actor"
                    and len(call.args) >= 3
                ):
                    continue
                expression = call.args[2]
                if isinstance(expression, ast.Name):
                    allowed = constants[expression.id]
                elif isinstance(expression, ast.Call) and expression.args:
                    allowed = frozenset(ast.literal_eval(expression.args[0]))
                else:
                    raise AssertionError("Unrecognized role declaration: " + path.name)
                result.append(
                    (
                        route.func.attr.upper(),
                        "/api/management/v1" + str(route.args[0].value),
                        allowed,
                    )
                )
    return result


def matrix() -> list[dict]:
    rows = []
    for method, endpoint, allowed in policies():
        for role in ROLES:
            expected = role in allowed | {"ADMINISTRATOR", "PLATFORM_ADMIN"}
            try:
                _actor("test-principal", role, allowed)
                actual = True
            except GatewayUnavailable:
                actual = False
            rows.append(
                dict(
                    method=method,
                    endpoint=endpoint,
                    role=role,
                    expected_allowed=expected,
                    actual_allowed=actual,
                    boundary="authorization helper; resource HTTP validation is separate",
                )
            )
    return rows
