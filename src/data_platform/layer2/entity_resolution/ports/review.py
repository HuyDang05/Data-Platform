from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ReviewCapability:
    published: bool = False
    contract_version: str | None = None


class ReviewOutcomeConsumer(Protocol):
    @property
    def capability(self) -> ReviewCapability: ...
    def get(self, organization_id: str, binding: str) -> Mapping[str, object] | None: ...
