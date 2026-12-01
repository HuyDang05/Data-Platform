import asyncio

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from tests.layer4_access.support.unified_access_support import Audit, dependencies, query


class CapturingAudit(Audit):
    def __init__(self, calls: list[str]) -> None:
        super().__init__(calls)
        self.event: object | None = None

    async def append_and_acknowledge(self, event: object) -> None:
        self.calls.append("audit")
        self.event = event


def test_audit_metadata_excludes_query_credentials_rows_and_payloads() -> None:
    calls: list[str] = []
    audit = CapturingAudit(calls)
    asyncio.run(
        ExecuteKnowledgeQuery(dependencies(calls, audit=audit)).execute(
            query().model_copy(update={"text_query": "CANARY_QUERY_SECRET"}),
            {"authorization": "CANARY_CREDENTIAL"},
        )
    )
    assert audit.event is not None
    serialized = audit.event.model_dump_json()  # type: ignore[union-attr]
    for forbidden in ("CANARY_QUERY_SECRET", "CANARY_CREDENTIAL", '"value":"safe"'):
        assert forbidden not in serialized
