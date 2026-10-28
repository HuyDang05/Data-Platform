# ruff: noqa: E501

import pytest

from data_platform.layer2.entity_resolution.composition import build_entity_resolution_runtime
from data_platform.layer2.entity_resolution.ports import ReviewCapability


def test_local_runtime_keeps_review_auto_link_and_assist_gated() -> None:
    runtime = build_entity_resolution_runtime()
    assert not runtime.review_capability.published and not runtime.auto_link_enabled and not runtime.assist_enabled
    with pytest.raises(ValueError):
        build_entity_resolution_runtime(auto_link_enabled=True)
    with pytest.raises(ValueError):
        build_entity_resolution_runtime(review_capability=ReviewCapability(published=True))
