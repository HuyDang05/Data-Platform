from data_platform.layer2_processing.m05_entity_resolution.domain import (
    ResolutionSession,
    build_transition,
    freeze,
)


def test_redelivery_and_reviewed_split_have_no_silent_cascade() -> None:
    session = ResolutionSession("s", "org-a", "effect", "input", "policy")
    frozen = freeze(session, ("a", "b"), ())
    assert freeze(frozen, ("b", "a"), ()) is frozen
    split = build_transition("SPLIT", (("a", "b"),), (("a",), ("b",)), reviewed=True)
    assert split.anchor == "a"
