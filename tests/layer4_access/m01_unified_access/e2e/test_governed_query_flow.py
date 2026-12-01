import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.application.capability import (
    ReadKnowledgeCapabilities,
)
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    AuditUnavailable,
    Cancelled,
)
from data_platform.layer4_access.m01_unified_access.infrastructure.readiness import (
    StaticReadinessRegistry,
)
from tests.layer4_access.support.unified_access_support import (
    Audit,
    Policy,
    Runtime,
    dependencies,
    query,
)


def test_cp01_allowed_fake_boundary_obeys_complete_release_order() -> None:
    calls: list[str] = []
    response = asyncio.run(ExecuteKnowledgeQuery(dependencies(calls)).execute(query(), object()))
    assert response.status == "ANSWERED"
    assert calls == [
        "identity",
        "quota",
        "pre",
        "heads",
        "plan",
        "retrieve:branch",
        "compose",
        "post",
        "policy-revalidate",
        "head-revalidate",
        "audit",
    ]


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"policy": Policy([], fail_pre=True)}, AccessDenied),
        ({"audit": Audit([], fail=True)}, AuditUnavailable),
        ({"runtime": Runtime(cancelled=True)}, Cancelled),
    ],
)
def test_cp01_terminal_failures_never_return_content(
    kwargs: dict[str, object], error: type[Exception]
) -> None:
    calls: list[str] = []
    if "policy" in kwargs:
        kwargs["policy"] = Policy(calls, fail_pre=True)
    if "audit" in kwargs:
        kwargs["audit"] = Audit(calls, fail=True)
    with pytest.raises(error):
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls, **kwargs)).execute(query(), object())  # type: ignore[arg-type]
        )


def test_cp01_capability_is_unavailable_without_accepted_evidence() -> None:
    snapshot = ReadKnowledgeCapabilities(StaticReadinessRegistry({})).execute(query().deadline)
    assert all(item.state == "UNAVAILABLE" for item in snapshot.capabilities.values())
