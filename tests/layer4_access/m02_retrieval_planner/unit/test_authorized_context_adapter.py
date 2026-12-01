# ruff: noqa: ANN001

import pytest

from data_platform.layer4_access.m02_retrieval_planner.domain.errors import PlannerError
from data_platform.layer4_access.m02_retrieval_planner.infrastructure.authorized_context import (
    authorized_values,
)


def test_adapter_intersects_without_spoofing_server_context(request_factory) -> None:
    request = request_factory(authorized_sources=("ok",), client_sources=("ok", "spoof"))
    _, authorized, client = authorized_values(request.authorization, request.query.client_filters)
    assert authorized.intersect(client).source_ids == frozenset({"ok"})


def test_adapter_rejects_filter_scope_outside_permitted_scope(request_factory) -> None:
    request = request_factory()
    forged = request.authorization.model_copy(
        update={
            "filters": request.authorization.filters.model_copy(update={"scope_keys": ("other",)})
        }
    )
    with pytest.raises(PlannerError):
        authorized_values(forged, request.query.client_filters)
