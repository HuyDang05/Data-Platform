"""Safety gate: secret-like fields skip LLM; restricted samples never enter prompts."""

from __future__ import annotations

from collections.abc import Sequence

from data_platform.layer1.domain.safety import FieldObservation, detect_credential_like


def llm_gate_allows(fields: Sequence[FieldObservation]) -> tuple[bool, str | None]:
    hits = detect_credential_like(fields)
    if hits:
        return False, hits[0].reason_code
    return True, None


def prompt_safe_fields(fields: Sequence[FieldObservation]) -> tuple[dict[str, str | None], ...]:
    """Names, types, comments only — never sample_pattern (restricted/PII values)."""
    return tuple(
        {
            "name": field.name,
            "source_datatype": field.source_datatype,
            "comment": field.comment,
        }
        for field in fields
    )
