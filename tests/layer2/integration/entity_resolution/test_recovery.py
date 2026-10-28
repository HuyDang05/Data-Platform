from data_platform.layer2.entity_resolution.application.commands import RecoverResolution
from data_platform.layer2.entity_resolution.domain import advance
from data_platform.layer2.entity_resolution.infrastructure.recovery import claim_stale_sessions


def test_recovery_resumes_after_last_durable_receipt() -> None:
    checkpoint = advance(None, "CANDIDATE", 17, "a" * 64)
    assert RecoverResolution()(checkpoint) == ("CANDIDATE", 17)
    sessions = (type("S", (), {"session_id": "b"})(), type("S", (), {"session_id": "a"})())
    assert claim_stale_sessions(sessions, 1)[0].session_id == "a"
