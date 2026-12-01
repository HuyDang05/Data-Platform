"""Deterministic, non-sensitive M02 test builders."""

import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m02_ingestion.domain import (
    BsonValue,
    array,
    document,
)
from data_platform.layer2_processing.m02_ingestion.ports.asset_reader import (
    StructuredPage,
    StructuredPageRecord,
)

ROOT = Path(__file__).resolve().parents[4]


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 10, 27, tzinfo=UTC)


class SequentialIds:
    def __init__(self) -> None:
        self.value = 100

    def new(self) -> UUID:
        self.value += 1
        return UUID(f"00000000-0000-4000-8000-{self.value:012d}")


class FakeReader:
    def __init__(self, pages: list[StructuredPage]) -> None:
        self.pages = pages
        self.calls: list[str | None] = []

    def read_page(self, _binding: object, _policy: object, *, cursor: str | None) -> StructuredPage:
        self.calls.append(cursor)
        return self.pages.pop(0)


def command() -> ProcessingStepCommandV1:
    path = (
        ROOT
        / "specs"
        / "l2-m01-processing-workflow"
        / "contracts"
        / "examples"
        / "processing-step-command-m02-resume-v1.json"
    )
    value = json.loads(path.read_text(encoding="utf-8"))
    value["attempt"] = 1
    value["fencing_token"] = 1
    value["checkpoint"] = None
    value["command_id"] = "00000000-0000-4000-8000-000000006201"
    return ProcessingStepCommandV1.model_validate(value)


def customer_document(identifier: str = "C-001") -> BsonValue:
    return document(
        (
            ("_id", BsonValue("STRING", identifier)),
            ("name", BsonValue("STRING", "An Nguyen")),
            ("active", BsonValue("BOOLEAN", True)),
            ("score", BsonValue("INT32", "7")),
            ("tags", array((BsonValue("STRING", "gold"), BsonValue("STRING", "support")))),
        )
    )


def page(*, cursor: str | None = None, identifier: str = "C-001") -> StructuredPage:
    record = customer_document(identifier)
    return StructuredPage(
        "a" * 64,
        (StructuredPageRecord(0, record, 96, "b" * 64),),
        96,
        cursor,
        cursor or "EOF2:" + "c" * 64,
        datetime(2026, 10, 27, tzinfo=UTC),
        "BATCH_OBSERVED",
        "mongodb-operation-time:1",
        "d" * 64,
        True,
    )


__all__ = ["FakeReader", "FixedClock", "SequentialIds", "command", "customer_document", "page"]
