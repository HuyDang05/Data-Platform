"""E2E F004A: rerun reuse, new content version, failed reindex keeps last-known-good."""

from __future__ import annotations

from hashlib import sha256
from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.contracts.errors import Layer1V4ErrorCode
from data_platform.layer1.domain.document_index import ChunkLifecycleState, DocumentIndexState
from integration.layer1.test_f004_index_versioning import _Catalog
from integration.layer1.test_f004_indexing import (
    FIXTURES,
    _content,
    _executor,
    _metadata,
    _running,
    _Version,
)

PAYROLL = FIXTURES / "data-dictionary-payroll.docx"
PAYROLL_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@pytest.mark.e2e
def test_index_rerun_version_and_failed_reindex() -> None:
    asset_id = uuid4()
    asset, content, checksum = _content(asset_id, PAYROLL, PAYROLL_MIME)
    unit = _Catalog(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, checksum)),)},
    )
    first_run, first_message = _running(asset_id, checksum)
    first = _executor(unit, {asset_id: content}).execute(first_run, first_message)
    assert first.status == "succeeded"
    assert unit.index is not None
    assert unit.index.state is DocumentIndexState.INDEXED
    first_snapshot = unit.index.current_index_snapshot_id
    first_chunks = len(unit.chunks)

    reuse_run, reuse_message = _running(asset_id, checksum)
    reused = _executor(unit, {asset_id: content}).execute(reuse_run, reuse_message)
    assert reused.status == "succeeded"
    assert unit.successes[-1]["reused_artifacts"] is True
    assert len(unit.chunks) == first_chunks
    assert unit.index.current_index_snapshot_id == first_snapshot

    mutated_payload = content.payload + b"\n"
    new_checksum = sha256(mutated_payload).hexdigest()
    unit.versions[asset_id] = (
        _Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, new_checksum)),
    )
    mutated = DocumentContent(
        content.canonical_reference,
        new_checksum,
        content.media_type,
        mutated_payload,
    )
    version_run, version_message = _running(asset_id, new_checksum)
    versioned = _executor(unit, {asset_id: mutated}).execute(version_run, version_message)
    assert versioned.status == "succeeded"
    assert unit.successes[-1]["reused_artifacts"] is False
    assert unit.index.current_index_snapshot_id != first_snapshot
    assert any(chunk.state is ChunkLifecycleState.SUPERSEDED for chunk in unit.chunks)

    enc_path = FIXTURES / "encrypted.pdf"
    enc_asset, enc_content, enc_sum = _content(asset_id, enc_path, "application/pdf")
    unit.assets[asset_id] = enc_asset
    unit.versions[asset_id] = (
        _Version(1, _metadata(enc_path.name, "application/pdf", enc_sum, encrypted=True)),
    )
    good_snapshot = unit.index.current_index_snapshot_id
    fail_run, fail_message = _running(asset_id, enc_sum)
    failed = _executor(unit, {asset_id: enc_content}).execute(fail_run, fail_message)
    assert failed.status == "failed"
    assert Layer1V4ErrorCode.PARSE_BLOCKED.value in unit.failures
    assert unit.index.state is DocumentIndexState.INDEXED
    assert unit.index.current_index_snapshot_id == good_snapshot
