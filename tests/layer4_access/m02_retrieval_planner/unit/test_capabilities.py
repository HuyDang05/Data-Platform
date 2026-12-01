import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.capabilities import (
    Capability,
    CapabilityModality,
    CapabilityState,
)
from data_platform.layer4_access.m02_retrieval_planner.domain.errors import PlannerError
from data_platform.layer4_access.m02_retrieval_planner.domain.filters import FilterSet
from data_platform.layer4_access.m02_retrieval_planner.domain.values import SelectorMode, VersionRef


def capability(**changes: object) -> Capability:
    values = dict(
        scope_key="s",
        modality=CapabilityModality.DENSE,
        state=CapabilityState.AVAILABLE,
        producer=VersionRef("p", 1, "a" * 64),
        supported_dimensions=frozenset({"SOURCE"}),
        selector_modes=frozenset({SelectorMode.CURRENT}),
        profile_root="a" * 64,
        model_id="m",
        model_revision="r",
    )
    values.update(changes)
    return Capability(**values)


def test_capability_enforces_filter_and_selector_coverage() -> None:
    item = capability()
    item.require_filters(FilterSet(source_ids=frozenset({"s"})))
    with pytest.raises(PlannerError):
        item.require_selector(SelectorMode.PINNED_MANIFEST)


def test_dense_profile_is_all_or_nothing() -> None:
    with pytest.raises(PlannerError):
        capability(model_revision=None).require_text_profile()
