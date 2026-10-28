"""Framework-free normalization rule outcomes."""

from dataclasses import dataclass

from data_platform.layer2.cleaning_normalization.public.v1 import NormalizedValueV1


@dataclass(frozen=True, slots=True)
class Transformation:
    reason_code: str
    before_checksum: str
    after_checksum: str


@dataclass(frozen=True, slots=True)
class NormalizationOutcome:
    value: NormalizedValueV1 | None
    transformations: tuple[Transformation, ...] = ()
    observation_code: str | None = None


__all__ = ["NormalizationOutcome", "Transformation"]
