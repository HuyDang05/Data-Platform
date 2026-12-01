from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from data_platform.layer2_processing.m03_document_extraction.application import (
    ExtractNextUnit,
    UnitWork,
)
from data_platform.layer2_processing.m03_document_extraction.domain import (
    CheckpointPosition,
    ExtractionCheckpoint,
    ExtractionSession,
)
from data_platform.layer2_processing.m03_document_extraction.infrastructure.parsers import (
    StrictTextParser,
)
from tests.layer2_processing.m03_document_extraction.unit.helpers import unit


class Registry:
    def __init__(self, parser: object) -> None:
        self.parser = parser

    def resolve(self, format_name: str) -> object:
        return self.parser


class Runner:
    def run(self, parser: object, parser_unit: object) -> object:
        return parser.parse_unit(parser_unit)  # type: ignore[attr-defined]


@pytest.mark.unit
def test_parser_result_is_validated_as_one_deterministic_unit() -> None:
    parser = StrictTextParser(lambda _reference: b"first\n\nsecond")
    now = datetime.now(UTC)
    session = ExtractionSession(
        uuid4(), "acme", "a" * 64, "PARSING", 1, 1, 1, 3, now + timedelta(minutes=1)
    )
    checkpoint = ExtractionCheckpoint(
        uuid4(),
        2,
        "b" * 64,
        "PARSING",
        CheckpointPosition("TXT", 0, 1),
        raw_file_identity_digest="c" * 64,
        parser_policy_digest="d" * 64,
    )
    service = ExtractNextUnit(Registry(parser), Runner())  # type: ignore[arg-type]
    result = service(UnitWork(session, checkpoint, unit("TXT")))
    assert [item.text for item in result.elements] == ["first", "second"]


@pytest.mark.unit
def test_wrong_unit_identity_is_rejected() -> None:
    parser = StrictTextParser(lambda _reference: b"text")
    parser_unit = unit("TXT")

    class WrongRunner:
        def run(self, parser: object, value: object) -> object:
            result = parser.parse_unit(value)  # type: ignore[attr-defined]
            return replace(result, unit_id="f" * 64)

    now = datetime.now(UTC)
    session = ExtractionSession(
        uuid4(), "acme", "a" * 64, "PARSING", 1, 1, 1, 3, now + timedelta(minutes=1)
    )
    checkpoint = ExtractionCheckpoint(
        uuid4(),
        2,
        "b" * 64,
        "PARSING",
        CheckpointPosition("TXT", 0, 1),
        raw_file_identity_digest="c" * 64,
        parser_policy_digest="d" * 64,
    )
    with pytest.raises(ValueError, match="BINDING"):
        ExtractNextUnit(Registry(parser), WrongRunner())(  # type: ignore[arg-type]
            UnitWork(session, checkpoint, parser_unit)
        )
