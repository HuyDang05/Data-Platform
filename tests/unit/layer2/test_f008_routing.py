"""US1: SQL TABLE/VIEW route to STRUCTURED_EXTRACTION."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.routing import route_intake
from unit.layer2.conftest_f008 import intake_policy, valid_plan_document


@pytest.mark.unit
def test_postgresql_table_routes_structured_extraction() -> None:
    route = route_intake(valid_plan_document(asset_type="TABLE"), intake_policy())

    assert route == "STRUCTURED_EXTRACTION"


@pytest.mark.unit
def test_postgresql_view_routes_structured_extraction() -> None:
    route = route_intake(valid_plan_document(asset_type="VIEW"), intake_policy())

    assert route == "STRUCTURED_EXTRACTION"


@pytest.mark.unit
def test_mixed_processors_still_select_structured_extraction() -> None:
    plan = valid_plan_document()
    object.__setattr__(
        plan,
        "recommended_processors",
        ("DOCUMENT_EXTRACTION", "STRUCTURED_EXTRACTION"),
    )

    assert route_intake(plan, intake_policy()) == "STRUCTURED_EXTRACTION"


@pytest.mark.unit
def test_missing_structured_extraction_is_unsupported() -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "recommended_processors", ("DOCUMENT_EXTRACTION",))

    with pytest.raises(Layer2Error) as error:
        route_intake(plan, intake_policy())
    assert error.value.code == Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED
