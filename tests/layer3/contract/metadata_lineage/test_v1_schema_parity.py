import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from data_platform.layer3.metadata_lineage.public.v1 import (
    HeadReadResultV1,
    LineageReadRequestV1,
    ManifestIntakeRequestV1,
    MaterializationReceiptV1,
    ReferenceValidationReceiptV1,
    ResyncCommandV1,
)

ROOT = Path("specs/017-l3-m04-metadata-evidence-lineage-store/contracts")
CASES = {
    "manifest-intake-v1": ManifestIntakeRequestV1,
    "reference-validation-v1": ReferenceValidationReceiptV1,
    "materialization-receipt-v1": MaterializationReceiptV1,
    "head-eligibility-v1": HeadReadResultV1,
    "lineage-read-v1": LineageReadRequestV1,
    "status-resync-v1": ResyncCommandV1,
}


@pytest.mark.contract
@pytest.mark.parametrize(("name", "model"), CASES.items())
def test_design_example_validates_in_schema_and_runtime(name: str, model: type) -> None:
    schema = json.loads((ROOT / f"{name}.schema.json").read_text(encoding="utf-8"))
    example = json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(example)
    value = model.model_validate(example)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(
        value.model_dump(mode="json", exclude_none=True)
    )


@pytest.mark.contract
def test_contracts_reject_unknown_fields_and_major_versions() -> None:
    example = json.loads(
        (ROOT / "examples" / "manifest-intake-v1.json").read_text(encoding="utf-8")
    )
    with pytest.raises(ValidationError):
        ManifestIntakeRequestV1.model_validate({**example, "private_payload": "no"})
    with pytest.raises(ValidationError):
        ManifestIntakeRequestV1.model_validate({**example, "schema_version": "2.0"})
