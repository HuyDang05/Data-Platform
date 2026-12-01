"""Reference pins and reachability-driven cleanup."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetentionPin:
    reference_id: str
    kind: str
    active: bool = True


def cleanup_allowed(
    reference_id: str, pins: tuple[RetentionPin, ...], is_orphan: bool, dry_run: bool
) -> bool:
    if not dry_run:
        raise ValueError("cleanup decision requires prior dry run")
    return is_orphan and not any(pin.active and pin.reference_id == reference_id for pin in pins)


__all__ = ["RetentionPin", "cleanup_allowed"]
