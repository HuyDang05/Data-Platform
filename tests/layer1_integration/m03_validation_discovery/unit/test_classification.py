import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.classification import classify
from data_platform.layer1_integration.m03_validation_discovery.domain.values import ChangeType


@pytest.mark.unit
def test_all_change_precedence() -> None:
    old = [{"kind": "COLUMN", "identity": "t.a", "attributes": {"native_type": "int"}}]
    assert classify(None, old).change_type is ChangeType.INITIAL
    assert classify(old, old).change_type is ChangeType.NO_CHANGE
    assert classify(old, old, config_changed=True).change_type is ChangeType.CONFIG_ONLY
    added = [*old, {"kind": "COLUMN", "identity": "t.b", "attributes": {}}]
    assert classify(old, added).change_type is ChangeType.NON_BREAKING
    assert classify(added, old).change_type is ChangeType.BREAKING
    changed = [{"kind": "COLUMN", "identity": "t.a", "attributes": {"native_type": "text"}}]
    assert classify(old, changed).change_type is ChangeType.BREAKING
