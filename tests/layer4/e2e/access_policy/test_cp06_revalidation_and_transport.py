from types import SimpleNamespace

from data_platform.layer4.access_policy.adapters.m01_handoff import release_candidate


def test_cp06_release_requires_final_release_outcome() -> None:
    post = SimpleNamespace(transformed_output={"safe": True})
    authority = SimpleNamespace(outcome="DENY")
    assert release_candidate(post, authority) is None
