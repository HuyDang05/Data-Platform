# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_non_plan_diagnostics_exclude_query_token_secret_and_denied_id(request_factory) -> None:
    canaries = ("RAW-QUERY", "TOKEN-SECRET", "DENIED-ID")
    request = request_factory(
        query_kind="AMBIGUOUS_IDENTITY",
        requested_mode="AUTO",
        anchor_kind=None,
        client_sources=(canaries[2],),
    )
    payload = build_retrieval_planner().plan(request).model_dump_json()
    assert all(canary not in payload for canary in canaries)
