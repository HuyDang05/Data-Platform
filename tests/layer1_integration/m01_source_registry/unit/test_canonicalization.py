from data_platform.layer1_integration.m01_source_registry.domain.canonicalization import (
    canonical_hash,
    canonical_json,
)


def test_canonical_hash_is_order_independent() -> None:
    assert canonical_hash({"b": 2, "a": 1}) == canonical_hash({"a": 1, "b": 2})


def test_sensitive_values_are_redacted_before_hash_or_snapshot() -> None:
    serialized = canonical_json(
        {"endpoint": {"host": "db", "password": "canary"}, "authorization": "Bearer canary"}
    )
    assert "canary" not in serialized
    assert serialized.count("[REDACTED]") == 2
