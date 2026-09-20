"""Assemble prompt-classify-f005.v1 from rules/glossary/context evidence only."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from data_platform.layer1.domain.llm_gate import prompt_safe_fields
from data_platform.layer1.domain.llm_output import OUTPUT_SCHEMA_VERSION
from data_platform.layer1.domain.rules import FieldObservation

PROMPT_ID = "prompt-classify-f005.v1"


def assemble_classify_prompt(
    *,
    fields: Sequence[FieldObservation],
    glossary_candidates: Sequence[Mapping[str, object]],
    evidence_excerpts: Sequence[Mapping[str, object]],
    known_term_ids: Sequence[str],
    known_field_paths: Sequence[str],
) -> dict[str, object]:
    return {
        "prompt_id": PROMPT_ID,
        "schema_version": OUTPUT_SCHEMA_VERSION,
        "instructions": (
            "Propose semantic claims as a JSON object. Do not emit tools, SQL, "
            "HTTP, or verification_status VERIFIED. Map only known term_ids."
        ),
        "fields": list(prompt_safe_fields(fields)),
        "glossary_candidates": [dict(item) for item in glossary_candidates],
        "evidence": [dict(item) for item in evidence_excerpts],
        "known_term_ids": list(known_term_ids),
        "known_field_paths": list(known_field_paths),
        "output_schema": {
            "claims": [
                {
                    "claim_type": (
                        "DOMAIN|BUSINESS_CONCEPT|BUSINESS_ENTITY|"
                        "PURPOSE|SENSITIVITY|PII|DESCRIPTION"
                    ),
                    "proposed_value": "string",
                    "term_id": "string|null",
                    "target_level": "ASSET|FIELD",
                    "target_field_path": "string|null",
                    "explanation": "string",
                    "evidence_ids": ["string"],
                    "confidence": "0..1",
                    "verification_status": "PROPOSED",
                }
            ]
        },
    }
