from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    AuditUnavailable,
)


def test_domain_errors_are_stable_and_do_not_embed_transport_data() -> None:
    assert AccessDenied.code == "L4_ACCESS_DENIED"
    assert AuditUnavailable.retryable is True
    assert not hasattr(AccessDenied("denied"), "status_code")
