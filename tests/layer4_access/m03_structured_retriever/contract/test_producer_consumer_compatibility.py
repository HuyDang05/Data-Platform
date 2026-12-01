from __future__ import annotations

import inspect

import pytest

from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedReadPortV1
from data_platform.layer4_access.m02_retrieval_planner.public.v1 import (
    PlanBindingV1,
    RetrievalStepV1,
)
from data_platform.layer4_access.m03_structured_retriever.infrastructure.m02_step import (
    ProducerContractGap,
)


@pytest.mark.contract
def test_current_m02_contract_is_explicitly_incomplete_for_m03() -> None:
    assert "structured_query" not in RetrievalStepV1.model_fields
    assert "projection_version" not in PlanBindingV1.model_fields
    error = ProducerContractGap.from_m02_types(RetrievalStepV1, PlanBindingV1)
    assert error.missing_fields == ("projection_version", "structured_query")


@pytest.mark.contract
def test_l3_dependency_is_the_public_protocol_only() -> None:
    assert inspect.isclass(CuratedReadPortV1)
