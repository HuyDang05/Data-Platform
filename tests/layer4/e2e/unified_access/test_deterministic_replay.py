import asyncio

from tests.layer4.unified_access_support import dependencies, query

from data_platform.layer4.unified_access.application import ExecuteKnowledgeQuery


def test_identical_inputs_produce_byte_identical_safe_output() -> None:
    first_calls: list[str] = []
    second_calls: list[str] = []
    first = asyncio.run(ExecuteKnowledgeQuery(dependencies(first_calls)).execute(query(), object()))
    second = asyncio.run(
        ExecuteKnowledgeQuery(dependencies(second_calls)).execute(query(), object())
    )
    assert first.model_dump_json() == second.model_dump_json()
    assert first_calls == second_calls
