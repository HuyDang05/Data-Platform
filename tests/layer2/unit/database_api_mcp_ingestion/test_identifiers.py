import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain.identifiers import (
    batch_id,
    binding_digest,
    content_key,
    cursor_digest,
    record_checksum,
    record_id,
    semantic_batch_key,
)
from tests.layer2.fixtures.database_api_mcp_ingestion.builders import customer_document


@pytest.mark.unit
def test_identity_domains_are_deterministic_and_do_not_alias() -> None:
    document = customer_document()
    binding = binding_digest({"organization": "org", "asset": "customers"})
    identifier = document.field("_id")
    first = record_id(binding, identifier)
    assert first == record_id(binding, identifier)
    body = record_checksum(binding, document, "observation-1")
    semantic = semantic_batch_key("effect-1", binding, "1.0", "ID_ASC", cursor_digest(None))
    batch = batch_id(semantic, [(first, body)], cursor_digest("next"))
    assert len({first, body, semantic, batch, content_key(b"value")}) == 5


@pytest.mark.unit
def test_fresh_effect_never_aliases_historical_batch() -> None:
    binding = binding_digest({"organization": "org", "asset": "customers"})
    cursor = cursor_digest(None)

    assert semantic_batch_key("effect-1", binding, "1.0", "ID_ASC", cursor) != (
        semantic_batch_key("effect-2", binding, "1.0", "ID_ASC", cursor)
    )


@pytest.mark.unit
def test_binding_or_body_change_changes_identity_material() -> None:
    left = customer_document("C-001")
    right = customer_document("C-002")
    binding = binding_digest({"organization": "org", "asset": "customers"})
    assert record_id(binding, left.field("_id")) != record_id(binding, right.field("_id"))
