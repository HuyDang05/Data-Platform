"""Assertion, exact support, finite wording, and POST-address values."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .fingerprint import namespaced_sha256


@dataclass(frozen=True, slots=True)
class SupportLink:
    assertion_id: str
    evidence_id: str
    role: str


@dataclass(frozen=True, slots=True)
class Assertion:
    step_id: str
    binding_ref: str
    claim_kind: str
    subject_id: str
    predicate: str
    statement: str
    wording_strength: str
    typed_value: Any = None
    support_ids: tuple[str, ...] = ()
    citation_ids: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()
    lineage_completeness: str = "NOT_APPLICABLE"
    gap_codes: tuple[str, ...] = ()
    conflict_group_ids: tuple[str, ...] = ()

    @property
    def assertion_id(self) -> str:
        identity = asdict(self)
        identity.pop("conflict_group_ids")
        return namespaced_sha256("data-platform.l4.m07.assertion.v1", identity)


@dataclass(frozen=True, slots=True)
class RedactionAddress:
    target_kind: str
    target_id: str
    json_pointer: str
    classification: str
    obligation_code: str | None = None

    @property
    def address_id(self) -> str:
        return namespaced_sha256("data-platform.l4.m07.redaction.v1", asdict(self))


def render_statement(predicate: str, value: Any, *, conditional: bool = False) -> tuple[str, str]:
    if predicate.casefold() in {"sla", "eligibility", "priority", "approval"}:
        raise ValueError("M07 cannot derive governed business conclusions")
    prefix = "Conditionally: " if conditional else ""
    return f"{prefix}{predicate} = {value!s}", "CONDITIONAL" if conditional else "FACTUAL"


__all__ = ["Assertion", "RedactionAddress", "SupportLink", "render_statement"]
