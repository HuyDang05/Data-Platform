"""Responses, errors and audit never carry base vectors, payload refs, PII, pre-mask text or SQL."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from data_platform.layer3_storage.m02_vector_index.infrastructure.audit import (
    MemoryAuditSink,
    safe_metadata,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import (
    AUDIT_EVENTS,
    CHUNK_VERSIONS,
)
from data_platform.layer3_storage.m02_vector_index.ports import AuditEvent
from tests.layer2_processing.m07_chunking_embedding.contract.materialization_fixtures import (
    SECRET_PII,
)
from tests.layer3_storage.support.vector_index_support import all_pages, build_pipeline


@pytest.mark.security
def test_search_response_and_audit_contain_no_payload_or_pii() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    response = pipeline.search(
        pipeline.lexical_query("liên hệ email"), pipeline.current("manifest-1", 1, 1)
    )
    serialized = response.model_dump_json()
    for forbidden in (*SECRET_PII, "m07-chunk-text:", "m07-dense:", "values", "text_masked"):
        assert forbidden not in serialized
    with pipeline.sessions() as session:
        audit = json.dumps(
            [dict(row) for row in session.execute(select(AUDIT_EVENTS)).mappings()], default=str
        )
        stored = session.execute(select(CHUNK_VERSIONS.c.text_masked)).scalars().all()
    assert audit and not any(secret in audit for secret in SECRET_PII)
    assert "embedding" not in audit and "m07-dense:" not in audit
    assert not any(secret in text for text in stored for secret in SECRET_PII)


@pytest.mark.security
def test_write_errors_are_safe_and_audit_rejects_payload_keys() -> None:
    pipeline = build_pipeline()
    page = next(all_pages(pipeline, pipeline.tasks("manifest-1", 1)[0]))
    bad = page.items[0].model_copy(update={"text_masked": "linh.mai@example.com secret"})
    result = pipeline.vector.write.write(page.model_copy(update={"items": (bad,)}))
    assert result.status == "FAILED" and "linh.mai" not in result.model_dump_json()
    for key in ("text", "embedding", "payload_ref", "password", "sql"):
        with pytest.raises(ValueError):
            safe_metadata(AuditEvent("E", "org", "c", "OK", datetime.now(UTC), ((key, "x"),)))
    with pytest.raises(ValueError):
        MemoryAuditSink().append(
            AuditEvent("E", "org", "c", "OK", datetime.now(UTC), (("note", "x" * 300),))
        )
