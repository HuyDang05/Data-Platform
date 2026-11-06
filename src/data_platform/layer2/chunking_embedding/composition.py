"""Explicit M07 composition; importing the module performs no global mount."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .infrastructure.profile_registry import ProfileRegistration, ProfileRegistry
from .infrastructure.tokenizer import FakeTokenizer
from .public.v1.registry import M07RegistryV1
from .public.v1.service import M07ServiceV1


@dataclass(frozen=True, slots=True)
class M07Composition:
    service: M07ServiceV1
    registry: M07RegistryV1
    tokenizer: Any
    exact_contracts_composed: bool


def compose_m07(
    *,
    handlers: dict[str, Any] | None = None,
    registrations: tuple[ProfileRegistration, ...] = (),
    tokenizer: Any | None = None,
    exact_contracts_composed: bool = False,
) -> M07Composition:
    registry = ProfileRegistry(registrations)
    return M07Composition(
        M07ServiceV1(**(handlers or {})),
        M07RegistryV1(registry),
        tokenizer or FakeTokenizer(),
        exact_contracts_composed,
    )


__all__ = ["M07Composition", "compose_m07"]
