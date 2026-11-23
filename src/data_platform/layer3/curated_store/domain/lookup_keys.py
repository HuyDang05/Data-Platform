"""Exact lookup keys that resolve a business identifier to a canonical entity.

The curated store owns how a name, code, e-mail or phone becomes a key, so the writer (records
and entity members) and the ``LOOKUP_ENTITY`` read normalize identically:

* NAME   - accent-folded (``Dang`` with tone marks -> ``dang``), lower-case, single-spaced
  words; EXACT or PREFIX.
* CODE   - upper-case without spaces (``qh-cust-001139`` -> ``QH-CUST-001139``).
* EMAIL  - SHA-256 of the lower-cased address (the address itself is never stored as a key).
* PHONE  - SHA-256 of the national digits (``+84 90 0011 38`` equals ``090001138``).

A record carries candidate keys for every allowlisted field path. Which entity a key resolves to
is decided by the entity type of the member that links the record (its M04 output checksum) to
the entity: only the fields that identify that type count (a buyer name on an order record names
the CUSTOMER, never the ORDER).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from hashlib import sha256
from typing import Final, Literal

KeyKind = Literal["NAME", "CODE", "EMAIL", "PHONE"]

#: field path -> key kind, for every path that may identify an entity.
RECORD_KEY_FIELDS: Final[Mapping[str, KeyKind]] = {
    "/full_name": "NAME",
    "/customer_code": "CODE",
    "/email": "EMAIL",
    "/phone": "PHONE",
    "/order_id": "CODE",
    "/ticket_id": "CODE",
}

#: entity type -> the record field paths that identify it.
ENTITY_KEY_FIELDS: Final[Mapping[str, frozenset[str]]] = {
    "CUSTOMER": frozenset({"/full_name", "/customer_code", "/email", "/phone"}),
    "ORDER": frozenset({"/order_id"}),
    "TICKET_COMPLAINT": frozenset({"/ticket_id"}),
}

MAX_KEY_LENGTH: Final = 256
MIN_PREFIX_LENGTH: Final = 2
_NON_WORD = re.compile(r"[^0-9a-z]+")


def fold_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.replace("\u0111", "d").replace("\u0110", "D"))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _NON_WORD.sub(" ", plain.lower()).strip()


def normalize_code(value: str) -> str:
    return re.sub(r"\s+", "", value).upper()


def _digest(label: str, value: str) -> str:
    return sha256(f"{label}:{value}".encode()).hexdigest()


def hash_email(value: str) -> str:
    return _digest("email", value.strip().lower())


def hash_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if digits.startswith("84") and len(digits) > 9:
        digits = "0" + digits[2:]
    return _digest("phone", digits)


def normalize_key(kind: KeyKind, value: str) -> str:
    """The stored/queried key value, or ``""`` when nothing identifying remains."""
    if kind == "NAME":
        key = fold_name(value)
    elif kind == "CODE":
        key = normalize_code(value)
    elif kind == "EMAIL":
        key = hash_email(value) if "@" in value else ""
    else:
        key = hash_phone(value) if len(re.sub(r"\D", "", value)) >= 8 else ""
    return key[:MAX_KEY_LENGTH]


def record_keys(fields: Mapping[str, object]) -> list[tuple[str, KeyKind, str]]:
    """``(field_path, kind, key)`` for every VALID allowlisted text value of a record body."""
    keys: set[tuple[str, KeyKind, str]] = set()
    for path, kind in RECORD_KEY_FIELDS.items():
        state = fields.get(path)
        if not isinstance(state, Mapping) or state.get("state") != "VALID":
            continue
        value = state.get("value")
        text = value.get("value") if isinstance(value, Mapping) else None
        if isinstance(text, str) and text.strip():
            key = normalize_key(kind, text)
            if key:
                keys.add((path, kind, key))
    return sorted(keys)


def identifying_pairs(entity_types: Iterable[str]) -> list[tuple[str, str]]:
    """``(entity_type, field_path)`` pairs a lookup may follow for the requested types."""
    wanted = set(entity_types) or set(ENTITY_KEY_FIELDS)
    return sorted(
        (entity_type, path)
        for entity_type, paths in ENTITY_KEY_FIELDS.items()
        if entity_type in wanted
        for path in paths
    )


__all__ = [
    "ENTITY_KEY_FIELDS",
    "MAX_KEY_LENGTH",
    "MIN_PREFIX_LENGTH",
    "RECORD_KEY_FIELDS",
    "KeyKind",
    "fold_name",
    "hash_email",
    "hash_phone",
    "identifying_pairs",
    "normalize_code",
    "normalize_key",
    "record_keys",
]
