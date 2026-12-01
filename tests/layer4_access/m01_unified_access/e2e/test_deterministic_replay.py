import asyncio

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from tests.layer4_access.support.unified_access_support import dependencies, query


def test_identical_inputs_produce_byte_identical_safe_output() -> None:
    first_calls: list[str] = []
    second_calls: list[str] = []
    first = asyncio.run(ExecuteKnowledgeQuery(dependencies(first_calls)).execute(query(), object()))
    second = asyncio.run(
        ExecuteKnowledgeQuery(dependencies(second_calls)).execute(query(), object())
    )
    assert first.model_dump_json() == second.model_dump_json()
    assert first_calls == second_calls
