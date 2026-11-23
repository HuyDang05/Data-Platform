import asyncio

import pytest
from tests.layer4.unified_access_support import (
    Composer,
    Planner,
    Registry,
    Retriever,
    dependencies,
    query,
)

from data_platform.layer4.unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4.unified_access.domain.errors import InvariantViolation
from data_platform.layer4.unified_access.domain.outcomes import BranchState, Requirement
from data_platform.layer4.unified_access.ports import PlanBranch


def test_required_failure_cannot_be_answered() -> None:
    calls: list[str] = []
    with pytest.raises(InvariantViolation):
        asyncio.run(
            ExecuteKnowledgeQuery(
                dependencies(
                    calls,
                    registry=Registry({"CURATED": Retriever(calls, BranchState.FAILED)}),
                )
            ).execute(query(), object())
        )


def test_optional_failure_with_required_result_is_partial() -> None:
    calls: list[str] = []
    planner = Planner(
        calls,
        (
            PlanBranch("required", "CURATED", Requirement.REQUIRED, 100),
            PlanBranch("optional", "GRAPH", Requirement.OPTIONAL, 100),
        ),
    )
    response = asyncio.run(
        ExecuteKnowledgeQuery(
            dependencies(
                calls,
                planner=planner,
                registry=Registry({"CURATED": Retriever(calls)}),
                composer=Composer(calls, "PARTIAL"),
            )
        ).execute(query(), object())
    )
    assert response.status == "PARTIAL"
