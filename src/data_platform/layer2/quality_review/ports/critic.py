from typing import Protocol

from data_platform.layer2.quality_review.domain.critic import CriticFinding


class CriticPort(Protocol):
    def find(
        self, target_set_ref: str, report_ref: str, budget: int
    ) -> tuple[CriticFinding, ...]: ...


__all__ = ["CriticPort"]
