# ruff: noqa: ANN001

import pytest
from pydantic import ValidationError

from data_platform.layer4_access import build_retrieval_planner


def test_too_short_deadline_is_typed_non_plan(request_factory) -> None:
    assert (
        build_retrieval_planner().plan(request_factory(deadline_ms=1)).status
        == "BUDGET_UNSATISFIABLE"
    )


def test_excessive_public_budget_is_rejected_at_contract_boundary(request_factory) -> None:
    request = request_factory()
    with pytest.raises(ValidationError):
        request.budget.__class__.model_validate({**request.budget.model_dump(), "max_steps": 17})
