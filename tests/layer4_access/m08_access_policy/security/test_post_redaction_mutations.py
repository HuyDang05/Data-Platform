from data_platform.layer4_access.m08_access_policy.domain.redaction import Action, apply_actions


def test_duplicate_secret_is_addressed_on_every_surface() -> None:
    targets = {
        "fact": {"value": "secret"},
        "assertion": {"statement": "secret"},
        "citation": {"snippet": "secret"},
    }
    actions = tuple(
        Action(target, f"/{next(iter(payload))}", "MASK") for target, payload in targets.items()
    )
    output, _ = apply_actions(targets, actions)
    assert "secret" not in repr(output)
