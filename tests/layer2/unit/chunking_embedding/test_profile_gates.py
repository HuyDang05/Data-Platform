from data_platform.layer2.chunking_embedding.infrastructure.profile_registry import ProfileRegistry


def test_missing_profile_and_fake_real_gate_are_explicit() -> None:
    capability = ProfileRegistry().capability("missing", require_real=True)
    assert not capability.available
    assert capability.blocker == "L2-EMBEDDING-PROFILE-MISSING"
