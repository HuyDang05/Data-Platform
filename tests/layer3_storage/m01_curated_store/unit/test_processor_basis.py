"""L3-M01 processor basis for real L2-M06 artifacts, whose contract ``processors`` is empty."""

from types import SimpleNamespace
from typing import Any

import pytest

from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.layer2_pages import (
    processor_basis,
)

pytestmark = pytest.mark.unit


def _artifact(processors: tuple[str, ...] = (), profile: str | None = None) -> Any:
    return SimpleNamespace(
        processors=tuple(SimpleNamespace(processor_kind=kind) for kind in processors),
        binding=SimpleNamespace(profile_digest=profile),
    )


def test_declared_processors_win() -> None:
    assert processor_basis(_artifact(("MODEL", "RULE")), {"processors": ["RULE"]}) == (
        "MODEL",
        "RULE",
    )


def test_payload_list_is_used_for_model_assisted_artifacts() -> None:
    value = {"value": "INVOICE", "processors": ["RULE", "MODEL"]}
    assert processor_basis(_artifact(profile="a" * 64), value) == ("RULE", "MODEL")


def test_rule_only_when_no_model_profile_is_pinned() -> None:
    assert processor_basis(_artifact(), 3) == ("RULE",)
    assert processor_basis(_artifact(), {"policy_code": "P-1"}) == ("RULE",)


@pytest.mark.parametrize("value", [None, {"value": 1}, {"processors": ["HUMAN"]}])
def test_model_profile_without_an_explicit_list_stays_unknown(value: Any) -> None:
    assert processor_basis(_artifact(profile="a" * 64), value) == ()
