import pytest

from data_platform.layer4_access.m08_access_policy.domain.redaction import Action, apply_actions


def test_copy_on_write_and_pointer_resolution() -> None:
    original = {"e": {"payload": {"phone": "12345678", "keep": 1}}}
    output, _ = apply_actions(original, (Action("e", "/payload/phone", "MASK", "last4-v1"),))
    assert output["e"]["payload"]["phone"] == "***5678"
    assert original["e"]["payload"]["phone"] == "12345678"
    with pytest.raises(ValueError):
        apply_actions(original, (Action("missing", "/x", "DROP"),))
