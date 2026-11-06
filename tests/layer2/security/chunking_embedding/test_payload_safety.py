import pytest

from data_platform.layer2.chunking_embedding.infrastructure.messaging.serialization import (
    safe_message,
)


def test_body_vector_and_secret_are_rejected_from_messages() -> None:
    assert safe_message({"state": "SEALED", "checksum": "a" * 64})
    for forbidden in ("body", "vector", "secret", "api_key"):
        with pytest.raises(ValueError):
            safe_message({forbidden: "leak"})
