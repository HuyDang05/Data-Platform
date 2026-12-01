from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    EmptySubtype,
    FieldState,
    InputKind,
    NormalizationInputBindingV1,
    NormalizedFieldV1,
    NormalizedValueV1,
    RawEvidenceReferenceV1,
    ValueKind,
)


def artifact() -> ImmutableArtifactReferenceV1:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=3),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="c" * 64,
    )


def evidence() -> RawEvidenceReferenceV1:
    return RawEvidenceReferenceV1(
        upstream_artifact=artifact(),
        source_identity="record",
        source_path="email",
        raw_value_checksum="d" * 64,
    )


def test_valid_field_requires_value_and_non_valid_field_forbids_it() -> None:
    value = NormalizedValueV1(kind=ValueKind.TEXT, value="hello")
    valid = NormalizedFieldV1(
        field_id="e" * 64,
        canonical_path="customer.name",
        state=FieldState.VALID,
        value=value,
        evidence=(evidence(),),
        mapping_rule_id="name-v1",
        transformation_reason="UNICODE_NFC",
        field_checksum="f" * 64,
    )
    assert valid.value == value
    with pytest.raises(ValidationError):
        NormalizedFieldV1.model_validate({**valid.model_dump(), "state": FieldState.MISSING})


def test_empty_state_is_distinct_and_input_binding_is_exact() -> None:
    empty = NormalizedFieldV1(
        field_id="1" * 64,
        canonical_path="customer.note",
        state=FieldState.EMPTY,
        empty_subtype=EmptySubtype.ZERO_LENGTH,
        evidence=(evidence(),),
        mapping_rule_id="note-v1",
        transformation_reason="SOURCE_EMPTY",
        field_checksum="2" * 64,
    )
    assert empty.value is None
    binding = NormalizationInputBindingV1(
        organization_id="org-a",
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        artifact=artifact(),
        source={
            "source_id": UUID(int=4),
            "config_version_id": UUID(int=5),
            "manifest_id": UUID(int=6),
            "manifest_version": 1,
            "reference_id": UUID(int=7),
            "asset_id": "asset",
        },
        upstream_batch_checksum="c" * 64,
        input_binding_digest="3" * 64,
    )
    assert binding.artifact.checksum_sha256 == binding.upstream_batch_checksum
