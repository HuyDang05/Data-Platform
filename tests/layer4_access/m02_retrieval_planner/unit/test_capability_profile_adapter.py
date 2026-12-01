# ruff: noqa: ANN001

from data_platform.layer4_access.m02_retrieval_planner.domain.values import SelectorMode
from data_platform.layer4_access.m02_retrieval_planner.infrastructure.capability_profile import (
    to_capability,
)


def test_current_graph_is_gated_until_token_mapping_is_confirmed(request_factory) -> None:
    profile = request_factory(capabilities=("GRAPH",)).capabilities[0]
    assert SelectorMode.CURRENT not in to_capability(profile).selector_modes
    assert (
        SelectorMode.CURRENT
        in to_capability(profile, current_graph_token_compatible=True).selector_modes
    )


def test_text_profile_roots_are_preserved(request_factory) -> None:
    profile = request_factory(
        query_kind="RELEVANT_TEXT",
        requested_mode="LEXICAL",
        anchor_kind=None,
        capabilities=("LEXICAL",),
    ).capabilities[0]
    assert to_capability(profile).vocabulary_root == "b" * 64
