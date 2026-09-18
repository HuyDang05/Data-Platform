"""MCP fixture variants for protocol, pagination and identity failures."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SERVER_PATH = Path(__file__).with_name("server.py")
_SPEC = importlib.util.spec_from_file_location("f003_mcp_fixture_server_variants", _SERVER_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("MCP fixture server is unavailable")
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MODULE
_SPEC.loader.exec_module(_MODULE)
FixtureMcpServer = _MODULE.FixtureMcpServer

VARIANTS = {
    "gold": "gold",
    "unsupported_profile": "unsupported_profile",
    "paginated": "paginated",
    "disconnect": "disconnect",
    "repeated_cursor": "repeated_cursor",
    "list_changed": "list_changed",
    "malformed": "malformed",
    "duplicate": "duplicate",
    "malicious_description": "malicious_description",
    "gold_v2": "gold_v2",
    "removal": "removal",
}


def fixture_server(variant: str = "gold") -> FixtureMcpServer:
    if variant not in VARIANTS:
        raise ValueError(f"unknown MCP fixture variant: {variant}")
    return FixtureMcpServer(variant=variant)
