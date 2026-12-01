import json
from pathlib import Path
from typing import Any

import pytest

from data_platform.layer3_storage.m01_curated_store.application.queries.read_entities import (
    ReadEntities,
)
from data_platform.layer3_storage.m01_curated_store.application.queries.read_records import (
    ReadRecords,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReadPage
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedReadRequestV1


def _request() -> CuratedReadRequestV1:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-read-v1.json")
    return CuratedReadRequestV1.model_validate(json.loads(path.read_text())["current"])


class _Repository:
    def __init__(self) -> None:
        self.requests: list[CuratedReadRequestV1] = []

    def read(self, request: CuratedReadRequestV1) -> ReadPage:
        self.requests.append(request)
        return ReadPage((), "stable-cursor")


@pytest.mark.unit
def test_entity_and_record_queries_preserve_visibility_limit_and_cursor() -> None:
    repository = _Repository()
    entity_response = ReadEntities(repository).execute(_request())
    assert entity_response.status == "OK" and entity_response.next_cursor == "stable-cursor"
    record_values: dict[str, Any] = _request().model_dump()
    record_values["query"] = {"query_kind": "LIST_RECORDS", "collection": "customers"}
    record_request = CuratedReadRequestV1.model_validate(record_values)
    record_response = ReadRecords(repository).execute(record_request)
    assert record_response.status == "OK"
    assert repository.requests[0].visibility == repository.requests[1].visibility


@pytest.mark.unit
def test_query_service_rejects_the_wrong_typed_query() -> None:
    with pytest.raises(ValueError):
        ReadRecords(_Repository()).execute(_request())
