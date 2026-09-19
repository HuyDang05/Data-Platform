"""E2E F004A: gold fixtures A/B/C index to INDEXED with structured chunks."""

from __future__ import annotations

from uuid import uuid4

import pytest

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


@pytest.mark.e2e
def test_index_documents_a_b_c_reach_indexed() -> None:
    inventory = (
        (
            FIXTURES / "data-dictionary-payroll.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "Nhân sự và tiền lương",
        ),
        (FIXTURES / "return-policy-sop.pdf", "application/pdf", "Dieu kien doi tra"),
        (FIXTURES / "customer-360-srs.md", "text/markdown", "Customer 360"),
    )
    for path, mime, needle in inventory:
        asset_id = uuid4()
        asset, content, checksum = _content(asset_id, path, mime)
        unit = _Unit(
            {asset_id: asset},
            {asset_id: (_Version(1, _metadata(path.name, mime, checksum)),)},
        )
        run, message = _running(asset_id, checksum)
        outcome = _executor(unit, {asset_id: content}).execute(run, message)
        assert outcome.status == "succeeded"
        saved = unit.persisted[0]
        assert saved["index"].state is DocumentIndexState.INDEXED
        texts = "\n".join(chunk.text for chunk in saved["chunks"])
        assert needle in texts
        assert saved["snapshot"].chunk_count == len(saved["chunks"]) > 0
