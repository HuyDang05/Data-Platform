from data_platform.layer4.access_policy.domain.audit import allowlist_audit


def test_forbidden_operational_values_never_enter_audit() -> None:
    values = {"request_id": "r", "raw_query": "select secret", "token": "bearer", "dsn": "db"}
    projection = allowlist_audit(values)
    assert projection == {"request_id": "r"}
