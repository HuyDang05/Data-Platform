"""Safe domain errors."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AccessPolicyError(Exception):
    code: str
    retryable: bool = False
    concealed: bool = True

    def __str__(self) -> str:
        return self.code
