import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import DependencyUnavailable
from data_platform.layer4_access.m01_unified_access.domain.outcomes import Requirement
from data_platform.layer4_access.m01_unified_access.ports import PlanBranch
from tests.layer4_access.support.unified_access_support import (
    Composer,
    Planner,
    Registry,
    dependencies,
    query,
)


def test_optional_unsupported_branch_is_partial() -> None:
    calls: list[str] = []
    planner = Planner(calls, (PlanBranch("optional", "GRAPH", Requirement.OPTIONAL, 100),))
    response = asyncio.run(
        ExecuteKnowledgeQuery(
            dependencies(
                calls,
                planner=planner,
                registry=Registry({}),
                composer=Composer(calls, "NO_MATCH"),
            )
        ).execute(query(), object())
    )
    assert response.status == "NO_MATCH"


def test_required_unsupported_branch_fails_honestly() -> None:
    calls: list[str] = []
    planner = Planner(calls, (PlanBranch("required", "GRAPH", Requirement.REQUIRED, 100),))
    with pytest.raises(DependencyUnavailable):
        asyncio.run(
            ExecuteKnowledgeQuery(
                dependencies(calls, planner=planner, registry=Registry({}))
            ).execute(query(), object())
        )
