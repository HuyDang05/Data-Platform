import json
from pathlib import Path

from jsonschema import Draft202012Validator

from data_platform.layer4_access.m01_unified_access.public.v1 import (
    GovernedKnowledgeResponseV1,
    KnowledgeAccessAuditMetadataV1,
    KnowledgeCapabilitySnapshotV1,
    KnowledgeQueryV1,
    SafeErrorV1,
)

ROOT = Path("specs/l4-m01-unified-access/contracts")
CASES = (
    ("knowledge-query-v1", KnowledgeQueryV1),
    ("governed-knowledge-response-v1", GovernedKnowledgeResponseV1),
    ("safe-error-v1", SafeErrorV1),
    ("audit-metadata-v1", KnowledgeAccessAuditMetadataV1),
    ("knowledge-capability-v1", KnowledgeCapabilitySnapshotV1),
)


def test_examples_validate_schema_and_runtime() -> None:
    for name, model in CASES:
        schema = json.loads((ROOT / f"{name}.schema.json").read_text(encoding="utf-8"))
        example = json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
            example
        )
        value = model.model_validate(example)
        assert set(schema["required"]).issubset(value.model_dump(mode="json", exclude_none=True))
