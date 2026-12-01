import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.audit import RedactedAuditSink


@pytest.mark.security
def test_audit_drops_secret_uri_payload_and_internal_id_fields() -> None:
    emitted: list[tuple[str, dict[str, object]]] = []
    sink = RedactedAuditSink(lambda event, fields: emitted.append((event, fields)))
    sink.emit(
        "graph.read",
        {
            "organization_id": "org-1",
            "status": "READY",
            "uri": "neo4j+s://secret",
            "password": "secret",
            "payload": "pii",
            "neo4j_id": 42,
        },
    )
    assert emitted == [("graph.read", {"organization_id": "org-1", "status": "READY"})]
