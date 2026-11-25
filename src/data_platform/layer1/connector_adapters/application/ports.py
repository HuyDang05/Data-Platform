"""Provider-neutral ports. Implementations belong to a later infrastructure slice."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ValidationProviderFact:
    name: str
    status: str
    detail: str | None = None
