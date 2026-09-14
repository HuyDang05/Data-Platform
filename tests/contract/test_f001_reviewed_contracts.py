"""Aggregate reviewed-contract and executable CLI coverage for F001."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest
import yaml
from scripts.dev import DOCUMENTED_COMMANDS, validate_runbook_commands
from scripts.verify_contracts import verify_reviewed_f001_contracts

CONTRACT_ROOT = Path("specs/002-register-postgresql-source/contracts")


@pytest.mark.contract
def test_all_reviewed_f001_http_and_message_contracts_validate_together() -> None:
    report = verify_reviewed_f001_contracts()
    openapi = cast(
        dict[str, Any],
        yaml.safe_load((CONTRACT_ROOT / "openapi.yaml").read_text(encoding="utf-8")),
    )
    message = cast(
        dict[str, Any],
        json.loads((CONTRACT_ROOT / "operation-task.schema.json").read_text(encoding="utf-8")),
    )

    assert report.openapi_operations == 11
    assert report.openapi_schemas == 22
    assert report.queue_examples == 1
    assert report.local_references > 0
    assert openapi["openapi"] == "3.1.0"
    assert message["additionalProperties"] is False
    assert not (
        {"password", "token", "dsn", "host", "database_name", "credential_ref", "metadata"}
        & set(message["properties"])
    )


@pytest.mark.contract
def test_f001_quickstart_commands_are_recognized_by_the_cli_dispatcher() -> None:
    report = validate_runbook_commands(DOCUMENTED_COMMANDS)
    commands = {
        item.argv[5]
        for item in report.commands
        if item.argv[:5] == ("uv", "run", "--frozen", "python", "scripts/dev.py")
        and len(item.argv) > 5
    }

    assert "specs/002-register-postgresql-source/quickstart.md" in report.documents
    assert {
        "crm-fixture",
        "source-register",
        "source-test",
        "source-discover",
        "asset-list",
        "asset-show",
        "asset-versions",
        "f001-demo",
    } <= commands
