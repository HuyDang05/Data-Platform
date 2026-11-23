from data_platform.layer4.access_policy.domain.audit import allowlist_audit, timing_bucket
from data_platform.layer4.access_policy.domain.errors import AccessPolicyError


def test_audit_drops_payloads_and_uses_buckets() -> None:
    assert allowlist_audit({"request_id": "r", "raw_query": "secret"}) == {"request_id": "r"}
    assert timing_bucket(51) == "LT_100MS"
    assert str(AccessPolicyError("L4-M08-DENIED")) == "L4-M08-DENIED"
