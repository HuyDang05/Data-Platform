# ruff: noqa: ANN001

import random

from data_platform.layer4_access import build_retrieval_planner


def test_reordered_scopes_and_capabilities_replay_byte_equivalently(request_factory) -> None:
    request = request_factory(
        scopes=("b", "a"),
        capabilities=("LEXICAL", "DENSE"),
        query_kind="RELEVANT_TEXT",
        requested_mode="AUTO",
        evidence_requirement="DISCOVERY_ONLY",
        anchor_kind=None,
    )
    shuffled = request.model_copy(
        update={
            "snapshot_bindings": tuple(reversed(request.snapshot_bindings)),
            "capabilities": tuple(
                random.sample(list(request.capabilities), len(request.capabilities))
            ),
        }
    )
    planner = build_retrieval_planner()
    assert planner.plan(request).model_dump_json() == planner.plan(shuffled).model_dump_json()
