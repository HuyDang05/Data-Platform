from __future__ import annotations

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m03_structured_retriever.application.ports import (
    CuratedCallOutcome,
)
from data_platform.layer4_access.m03_structured_retriever.domain.values import ExecutionBudget
from data_platform.layer4_access.m03_structured_retriever.public.v1 import (
    StructuredRetrievalResultV1,
)


@pytest.mark.security
def test_initial_profile_rejects_incoming_and_outgoing_cursor_without_reset() -> None:
    with pytest.raises(ValueError):
        ExecutionBudget(100, 10, cursor="tenant-policy-principal-purpose-filter-manifest")
    with pytest.raises(ValidationError):
        StructuredRetrievalResultV1.model_validate(
            {
                "request_id": "r",
                "correlation_id": "c",
                "plan_id": "p",
                "step_id": "s",
                "binding_ref": "b",
                "status": "NO_MATCH_IN_AUTHORIZED_SNAPSHOT",
                "hits": [],
                "next_cursor": "opaque",
                "port_call_count": 1,
                "page_count": 1,
            }
        )


@pytest.mark.security
def test_producer_cursor_is_not_silently_mixed_or_reset() -> None:
    outcome = CuratedCallOutcome(
        status="NOT_FOUND",
        request_id="r",
        correlation_id="c",
        organization_id="o",
        scope_key="s",
        next_cursor="opaque",
    )
    assert outcome.next_cursor == "opaque"
