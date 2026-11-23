from pathlib import Path


def test_openapi_declares_v1_security_contracts_and_statuses() -> None:
    value = Path("specs/018-l4-m01-unified-access/contracts/openapi-knowledge-v1.yaml").read_text(
        encoding="utf-8"
    )
    for token in (
        "openapi: 3.1.0",
        "VerifiedBearer",
        "knowledge-query-v1.schema.json",
        "governed-knowledge-response-v1.schema.json",
        "safe-error-v1.schema.json",
        "knowledge-capability-v1.schema.json",
    ):
        assert token in value
    for status in ('"400"', '"401"', '"403"', '"409"', '"429"', '"503"', '"504"'):
        assert status in value
