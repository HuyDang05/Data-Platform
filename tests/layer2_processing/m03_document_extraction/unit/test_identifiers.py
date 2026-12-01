from datetime import UTC, datetime

import pytest

from data_platform.layer2_processing.m03_document_extraction.domain import (
    canonical_json,
    fixed_coordinate,
)
from data_platform.layer2_processing.m03_document_extraction.domain.identifiers import (
    DOMAINS,
    digest,
)


@pytest.mark.unit
def test_canonical_json_and_domain_separation_are_stable() -> None:
    value = {"z": 1, "at": datetime(2026, 1, 1, tzinfo=UTC), "text": "é"}
    assert canonical_json(value) == (
        b'{"at":"2026-01-01T00:00:00.000000Z","text":"\xc3\xa9","z":1}'
    )
    identities = {digest(domain, value) for domain in DOMAINS.values()}
    assert len(identities) == len(DOMAINS)
    assert digest(DOMAINS["document"], value) == digest(DOMAINS["document"], value)
    assert fixed_coordinate("1.2345") == "1.234"
    with pytest.raises(TypeError):
        canonical_json({"float": 1.2})
