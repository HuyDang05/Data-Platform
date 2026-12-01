from data_platform.layer4_access.m07_context_evidence_composer.domain import (
    canonical_json,
    namespaced_sha256,
)


def test_canonical_json_and_fingerprint_are_order_independent() -> None:
    left = {"b": "đơn", "a": 1}
    right = {"a": 1, "b": "đơn"}
    assert canonical_json(left) == canonical_json(right)
    assert namespaced_sha256("v1", left) == namespaced_sha256("v1", right)
