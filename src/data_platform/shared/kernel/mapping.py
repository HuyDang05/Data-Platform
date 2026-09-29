"""Narrow Mapping[str, object] values for strict int/float/dict conversion."""

from __future__ import annotations

from collections.abc import Mapping


def as_int(value: object, default: int | None = None) -> int:
    if value is None:
        if default is not None:
            return default
        raise TypeError("expected int")
    if isinstance(value, bool):
        raise TypeError("expected int")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value)
    raise TypeError("expected int")


def as_float(value: object, default: float | None = None) -> float:
    if value is None:
        if default is not None:
            return default
        raise TypeError("expected float")
    if isinstance(value, bool):
        raise TypeError("expected float")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        return float(value)
    raise TypeError("expected float")


def as_object_mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise TypeError("expected mapping")
    return value


def as_object_list(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError("expected list")
    return value


def as_str_int_map(value: object) -> dict[str, int]:
    if value is None:
        return {}
    mapping = as_object_mapping(value)
    return {str(key): as_int(item) for key, item in mapping.items()}
