import pytest

from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    SourceId,
    SourceKey,
)

from .helpers import uuid7


def test_source_key_is_normalized_and_archival_does_not_change_it() -> None:
    assert SourceKey.parse("  CRM-Primary ").value == "crm-primary"


@pytest.mark.parametrize("value", ["ab", "1starts-wrong", "has space", "UPPER_case"])
def test_invalid_source_key_is_rejected(value: str) -> None:
    with pytest.raises(SourceRegistryError):
        SourceKey.parse(value)


def test_display_name_is_trimmed() -> None:
    assert DisplayName.parse("  CRM Primary  ").value == "CRM Primary"


def test_source_id_requires_uuid7() -> None:
    assert SourceId(uuid7(1)).value.version == 7
