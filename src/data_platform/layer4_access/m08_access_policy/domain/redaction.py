"""RFC 6901 resolution and deterministic redaction."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from .values import MAX_ACTIONS


@dataclass(frozen=True, slots=True)
class Action:
    target_id: str
    pointer: str
    action: str
    method_ref: str | None = None
    required: bool = True


def pointer_tokens(pointer: str) -> tuple[str, ...]:
    if not pointer.startswith("/"):
        raise ValueError("pointer must be absolute")
    return tuple(part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/"))


def order_actions(actions: tuple[Action, ...]) -> tuple[Action, ...]:
    if len(actions) > MAX_ACTIONS:
        raise ValueError("action bound exceeded")
    keys = [(item.target_id, item.pointer) for item in actions]
    if len(keys) != len(set(keys)):
        raise ValueError("conflicting redaction actions")
    return tuple(
        sorted(
            actions,
            key=lambda item: (
                item.target_id,
                -len(pointer_tokens(item.pointer)),
                item.pointer,
                0 if item.action == "DROP" else 1,
            ),
        )
    )


def apply_actions(
    targets: dict[str, Any], actions: tuple[Action, ...]
) -> tuple[dict[str, Any], tuple[Action, ...]]:
    output = deepcopy(targets)
    ordered = order_actions(actions)
    for item in ordered:
        if item.target_id not in output:
            raise ValueError("redaction target missing")
        parent: Any = output[item.target_id]
        tokens = pointer_tokens(item.pointer)
        for token in tokens[:-1]:
            parent = parent[int(token)] if isinstance(parent, list) else parent[token]
        key = tokens[-1]
        if item.action == "DROP":
            if isinstance(parent, list):
                parent.pop(int(key))
            else:
                del parent[key]
        elif item.action == "MASK":
            masked = "***" if item.method_ref != "last4-v1" else f"***{str(parent[key])[-4:]}"
            if isinstance(parent, list):
                parent[int(key)] = masked
            else:
                parent[key] = masked
        else:
            raise ValueError("unknown redaction action")
    return output, ordered
