import asyncio
import json
from typing import Any

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.ports import (
    AuthorizedContext,
    PostAuthorizedProjection,
)
from tests.layer4_access.support.unified_access_support import Policy, dependencies, query


class NestedMaskingPolicy(Policy):
    async def post_authorize(
        self, context: AuthorizedContext, payload: dict[str, Any]
    ) -> PostAuthorizedProjection:
        self.calls.append("post")
        sanitized = json.loads(json.dumps(payload).replace("safe", "[MASKED]"))
        sanitized["masked_fields"] = ["results.*.payload.value", "metadata.secret"]
        return PostAuthorizedProjection(sanitized, tuple(sanitized["masked_fields"]))


def test_only_post_authorized_nested_projection_is_serialized() -> None:
    calls: list[str] = []
    response = asyncio.run(
        ExecuteKnowledgeQuery(dependencies(calls, policy=NestedMaskingPolicy(calls))).execute(
            query(), object()
        )
    )
    serialized = response.model_dump_json()
    assert '"value":"safe"' not in serialized
    assert "[MASKED]" in serialized
    assert response.masked_fields == ("results.*.payload.value", "metadata.secret")
