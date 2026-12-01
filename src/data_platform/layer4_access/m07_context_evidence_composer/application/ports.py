"""Pure application boundary values; M07 intentionally declares no outbound I/O port."""

from dataclasses import dataclass

from ..domain.assertions import Assertion, RedactionAddress, SupportLink
from ..domain.evidence import CanonicalEvidence


@dataclass(frozen=True, slots=True)
class AdaptedBatch:
    step_id: str
    evidence: tuple[CanonicalEvidence, ...] = ()
    assertions: tuple[Assertion, ...] = ()
    support_links: tuple[SupportLink, ...] = ()
    redaction_addresses: tuple[RedactionAddress, ...] = ()
    warning_codes: tuple[str, ...] = ()
    successful: bool = True
    completed_empty: bool = False


__all__ = ["AdaptedBatch"]
