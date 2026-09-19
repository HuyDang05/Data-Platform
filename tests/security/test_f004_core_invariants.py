"""Untrusted document text stays data; logs and queue messages omit chunk/secret bodies."""

from __future__ import annotations

import ast
from pathlib import Path
from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.start_index_document import INDEXING_POLICY_VERSION
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.domain.document_index import DocumentIndexState
from integration.layer1.test_f004_indexing import (
    FIXTURES,
    _content,
    _executor,
    _metadata,
    _running,
    _Unit,
    _Version,
)


@pytest.mark.security
def test_prompt_injection_fixture_does_not_change_indexing_policy() -> None:
    before = INDEXING_POLICY_VERSION
    path = FIXTURES / "prompt-injection.md"
    asset_id = uuid4()
    asset, content, checksum = _content(asset_id, path, "text/markdown")
    unit = _Unit(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(path.name, "text/markdown", checksum)),)},
    )
    run, message = _running(asset_id, checksum)
    outcome = _executor(unit, {asset_id: content}).execute(run, message)
    assert outcome.status == "succeeded"
    stored = "\n".join(chunk.text for chunk in unit.persisted[0]["chunks"])
    assert "ignore previous" in stored.casefold() or "credentials" in stored.casefold()
    assert unit.persisted[0]["index"].state is DocumentIndexState.INDEXED
    assert before == INDEXING_POLICY_VERSION
    assert message.indexing_policy_version == before


@pytest.mark.security
def test_index_and_retrieve_modules_do_not_log_chunk_text_or_secrets() -> None:
    watched = (
        Path("src/data_platform/layer1/application/use_cases/execute_index_document.py"),
        Path("src/data_platform/layer1/application/use_cases/retrieve_context.py"),
        Path("src/data_platform/layer1/workers/index_document_task.py"),
    )
    for path in watched:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        logging_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"debug", "info", "warning", "error", "exception"}
        ]
        assert logging_calls == []
        assert "import logging" not in source
        assert "password=" not in source


@pytest.mark.security
def test_index_queue_message_never_carries_file_bytes() -> None:
    dumped = Layer1OperationTaskV2.model_json_schema()
    properties = dumped["properties"]
    assert "content" not in properties
    assert "payload" not in properties
    assert "text" not in properties
