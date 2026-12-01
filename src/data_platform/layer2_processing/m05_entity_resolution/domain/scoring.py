"""Integer score and versioned threshold classification."""

from dataclasses import dataclass

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import DecisionZone

from .canonicalization import digest


@dataclass(frozen=True, slots=True)
class Thresholds:
    auto_link_bp: int = 9_000
    review_bp: int = 7_000
    version: str = "baseline-1"
    auto_link_enabled: bool = False

    def __post_init__(self) -> None:
        if not 0 <= self.review_bp <= self.auto_link_bp <= 10_000:
            raise ValueError("invalid thresholds")

    @property
    def checksum(self) -> str:
        return digest("threshold-policy", self)


def classify(score_bp: int, thresholds: Thresholds) -> DecisionZone:
    if score_bp < thresholds.review_bp:
        return DecisionZone.NO_LINK
    if score_bp >= thresholds.auto_link_bp and thresholds.auto_link_enabled:
        return DecisionZone.AUTO_LINK
    return DecisionZone.NEEDS_REVIEW


__all__ = ["Thresholds", "classify"]
