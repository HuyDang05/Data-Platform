"""Celery-safe entry points delegating only to the public M07 service."""

from __future__ import annotations

from typing import Any

_service: Any | None = None


def configure_service(service: Any) -> None:
    global _service
    _service = service


def _call(operation: str, payload: dict[str, object]) -> object:
    if _service is None:
        raise RuntimeError("M07 worker service is not composed")
    return getattr(_service, operation)(payload)


def plan(payload: dict[str, object]) -> object:
    return _call("plan", payload)


def build(payload: dict[str, object]) -> object:
    return _call("build", payload)


def embed(payload: dict[str, object]) -> object:
    return _call("embed", payload)


def recover(payload: dict[str, object]) -> object:
    return _call("recover", payload)


def seal(payload: dict[str, object]) -> object:
    return _call("seal", payload)


__all__ = ["build", "configure_service", "embed", "plan", "recover", "seal"]
