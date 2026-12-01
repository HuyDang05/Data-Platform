from dataclasses import replace
from uuid import uuid4

import pytest

from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionBinding
from data_platform.layer2_processing.m03_document_extraction.domain.errors import BindingMismatch


def _binding() -> ExtractionBinding:
    return ExtractionBinding(
        organization_id="acme",
        run_id=uuid4(),
        step_run_id=uuid4(),
        source_id=uuid4(),
        config_version_id=uuid4(),
        manifest_id=uuid4(),
        manifest_version=1,
        reference_id=uuid4(),
        asset_id="file",
        adapter_key="drive",
        adapter_version="2",
        adapter_checksum="a" * 64,
        source_binding_digest="b" * 64,
        raw_file_identity_digest="c" * 64,
        parser_policy_digest="d" * 64,
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "field",
    [
        "organization_id",
        "run_id",
        "step_run_id",
        "source_id",
        "config_version_id",
        "manifest_id",
        "manifest_version",
        "reference_id",
        "asset_id",
        "adapter_key",
        "adapter_version",
        "adapter_checksum",
        "source_binding_digest",
        "raw_file_identity_digest",
        "parser_policy_digest",
    ],
)
def test_every_binding_mutation_fails(field: str) -> None:
    binding = _binding()
    current = getattr(binding, field)
    if isinstance(current, str):
        value = "x" * 64 if len(current) == 64 else f"{current}-changed"
    elif isinstance(current, int):
        value = current + 1
    else:
        value = uuid4()
    with pytest.raises(BindingMismatch):
        binding.assert_same_extraction(replace(binding, **{field: value}))
