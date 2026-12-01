from time import perf_counter

from data_platform.layer4_access.m08_access_policy.domain.redaction import Action, apply_actions


def test_post_5000_actions_is_bounded() -> None:
    targets = {f"t-{index}": {"value": "secret"} for index in range(5000)}
    actions = tuple(Action(key, "/value", "MASK") for key in targets)
    started = perf_counter()
    output, applied = apply_actions(targets, actions)
    assert len(output) == len(applied) == 5000
    assert perf_counter() - started < 2.0
