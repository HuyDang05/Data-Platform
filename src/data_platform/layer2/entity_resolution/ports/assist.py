from collections.abc import Mapping
from typing import Protocol


class UntrustedAssist(Protocol):
    def suggest(self, safe_features: Mapping[str, int]) -> tuple[str, ...]: ...
