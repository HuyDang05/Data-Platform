from __future__ import annotations

from types import SimpleNamespace

import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    ObservationCode,
    ObservationSeverity,
    ValidationObservationV1,
)
from data_platform.layer2_processing.wiring.executors import (
    DUPLICATE_KEY_CONFLICT,
    DUPLICATE_PRIMARY,
    DUPLICATE_REPLAY,
    _classify_duplicate_members,
    _review_reasons,
)


@pytest.mark.unit
def test_first_identical_copy_is_primary_and_later_copies_are_replays() -> None:
    profiles = {
        "late": (23040, "same", "QH-EVR-000023041"),
        "first": (0, "same", "QH-EVR-000000001"),
        "third": (30000, "same", "QH-EVR-000030001"),
    }
    roles = _classify_duplicate_members(
        [SimpleNamespace(member_ids=("late", "first", "third"))], profiles
    )

    assert roles["first"].code == DUPLICATE_PRIMARY
    assert roles["late"].code == DUPLICATE_REPLAY
    assert roles["late"].related_record_id == "first"
    assert roles["late"].related_business_id == "QH-EVR-000000001"
    assert roles["third"].code == DUPLICATE_REPLAY


@pytest.mark.unit
def test_same_key_with_different_content_is_a_conflict_for_every_member() -> None:
    profiles = {"a": (1, "content-a", "A"), "b": (2, "content-b", "B")}
    roles = _classify_duplicate_members([SimpleNamespace(member_ids=("a", "b"))], profiles)

    assert {role.code for role in roles.values()} == {DUPLICATE_KEY_CONFLICT}
    assert roles["b"].related_business_id == "A"


@pytest.mark.unit
def test_review_reasons_name_the_field_and_expected_type() -> None:
    def observation(
        code: ObservationCode, path: str, expected: str | None
    ) -> ValidationObservationV1:
        return ValidationObservationV1(
            observation_id=f"{len(path):064x}",
            code=code,
            severity=ObservationSeverity.WARNING,
            review_required=True,
            source_path=path,
            expected_type=expected,
            evidence_checksum="1" * 64,
            observation_checksum="2" * 64,
        )

    rules = [SimpleNamespace(source_paths=("/event_type",), canonical_path="/event_type")]
    reasons = _review_reasons(
        [
            observation(ObservationCode.UNMAPPED_ENUM, "/event_type", "ENUM"),
            observation(ObservationCode.UNMAPPED_ENUM, "/event_type", "ENUM"),
            observation(ObservationCode.UNMAPPED_FIELD, "/brand_new", None),
        ],
        rules,
    )

    assert [(item.code, item.canonical_path, item.expected_type) for item in reasons] == [
        ("UNMAPPED_ENUM", "/event_type", "ENUM"),
        ("UNMAPPED_FIELD", None, None),
    ]
