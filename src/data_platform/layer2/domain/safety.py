"""Recursive forbidden-key detection for public intake payloads."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode

FORBIDDEN_KEY_TOKENS = (
    "password",
    "token",
    "api_key",
    "apikey",
    "secret",
    "credential",
    "bearer",
    "refresh_token",
    "private_key",
    "secret_ref",
)


def _normalized_key(name: str) -> str:
    return "".join(character.lower() if character.isalnum() else "_" for character in name)


def _is_forbidden_key(name: str) -> bool:
    blob = _normalized_key(name)
    compact = blob.replace("_", "")
    for token in FORBIDDEN_KEY_TOKENS:
        marker = token.replace("_", "")
        if token in blob or marker in compact:
            return True
    return False


def forbidden_key_paths(value: object, *, prefix: str = "") -> tuple[str, ...]:
    hits: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            name = str(key)
            path = f"{prefix}.{name}" if prefix else name
            if _is_forbidden_key(name):
                hits.append(path)
            hits.extend(forbidden_key_paths(item, prefix=path))
        return tuple(hits)
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for index, item in enumerate(value):
            path = f"{prefix}[{index}]" if prefix else f"[{index}]"
            hits.extend(forbidden_key_paths(item, prefix=path))
    return tuple(hits)


def assert_no_forbidden_keys(value: object) -> None:
    if forbidden_key_paths(value):
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Payload contains forbidden keys",
        )
