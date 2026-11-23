"""Deterministic reading of a free-text Vietnamese question (no model, no network).

A question is reduced to one intent and at most one identity:

* identity — what the question is about: a canonical id (``ent_…``), a business code
  (``QH-CUST-…``, ``QH-ORD-…``, ``QH-TKT-…``), an e-mail, a phone number, or a person's name
  introduced by a cue word (``khách hàng``, ``anh``, ``chị`` …) or written in quotes;
* intent — ENTITY (facts about it), RELATIONSHIP (what it is linked to), PROVENANCE (where the
  data came from) or TEXT (no identity: a document/policy question for the text indexes).

Cue words are matched on the accent-folded text, so ``don hang cua`` and ``đơn hàng của`` read
the same. An explicit ``query_mode`` wins over cues: GRAPH asks for relationships, LINEAGE for
provenance, LEXICAL/DENSE/HYBRID always for text. One intent per question: a question that mixes
several is answered for its strongest identity-bound intent (relationships before provenance
before entity facts), never by guessing a combination.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final, Literal

Intent = Literal["ENTITY", "RELATIONSHIP", "PROVENANCE", "TEXT"]
KeyKind = Literal["ENTITY_ID", "CODE", "EMAIL", "PHONE", "NAME"]

_ENTITY_ID = re.compile(r"\bent_[0-9a-f]{32}\b")
_CODE = re.compile(r"\b[A-Za-z]{2,5}-[A-Za-z]{2,8}-\d{3,}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_PHONE = re.compile(r"(?<![\w+])(?:\+?84|0)(?:[ .-]?\d){8,10}\b")
_QUOTED = re.compile(r"[\"“”']([^\"“”']{2,80})[\"“”']")
_WORD = re.compile(r"[^\s,.;:!?()\[\]{}\"“”']+")

#: code segment -> the entity types a code of that family identifies.
_CODE_TYPES: Final = {
    "CUST": ("CUSTOMER",),
    "KH": ("CUSTOMER",),
    "ORD": ("ORDER",),
    "DH": ("ORDER",),
    "TKT": ("TICKET_COMPLAINT",),
    "TICKET": ("TICKET_COMPLAINT",),
}
#: folded cue (one or two words) that introduces a person's name.
_NAME_CUES: Final = (
    ("khach", "hang"),
    ("khach",),
    ("anh",),
    ("chi",),
    ("ong",),
    ("ba",),
    ("em",),
    ("ten",),
)
#: words that end a name even when capitalized (sentence words after the name; never a
#: common name part such as ``Thị``).
_NAME_STOP: Final = frozenset(
    {"co", "da", "dat", "mua", "la", "va", "o", "bi", "duoc", "can", "muon", "hoi"}
)
_RELATIONSHIP_CUES: Final = (
    "don hang cua",
    "cac don",
    "nhung don",
    "don nao",
    "bao nhieu don",
    "da dat",
    "da mua",
    "khieu nai cua",
    "phan anh cua",
    "ticket cua",
    "lien quan",
    "lien ket",
    "quan he",
    "thuoc ve",
    "cua don",
)
_PROVENANCE_CUES: Final = (
    "nguon goc",
    "lay tu dau",
    "tu dau ra",
    "tu nguon nao",
    "xuat xu",
    "truy vet",
    "truy xuat nguon",
    "lineage",
    "provenance",
)


@dataclass(frozen=True, slots=True)
class Identity:
    kind: KeyKind
    value: str
    entity_types: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Reading:
    intent: Intent
    identity: Identity | None = None


def fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.replace("đ", "d").replace("Đ", "D"))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", plain.lower()).strip()


def _code_types(code: str) -> tuple[str, ...]:
    family = code.split("-")[1].upper()
    return _CODE_TYPES.get(family, ())


def _name_after_cue(text: str) -> str | None:
    words = _WORD.findall(text)
    folded = [fold(word) for word in words]
    for index in range(len(words)):
        for cue in _NAME_CUES:
            end = index + len(cue)
            if tuple(folded[index:end]) != cue:
                continue
            name: list[str] = []
            for word, plain in zip(words[end:], folded[end:], strict=False):
                if not word[:1].isupper() or plain in _NAME_STOP or any(c.isdigit() for c in word):
                    break
                name.append(word)
            if name:
                return " ".join(name)
    return None


def identity_of(text: str) -> Identity | None:
    if match := _ENTITY_ID.search(text):
        return Identity("ENTITY_ID", match.group(0))
    if match := _CODE.search(text):
        return Identity("CODE", match.group(0).upper(), _code_types(match.group(0)))
    if match := _EMAIL.search(text):
        return Identity("EMAIL", match.group(0), ("CUSTOMER",))
    if match := _PHONE.search(text):
        return Identity("PHONE", match.group(0), ("CUSTOMER",))
    if match := _QUOTED.search(text):
        return Identity("NAME", match.group(1).strip(), ("CUSTOMER",))
    if name := _name_after_cue(text):
        return Identity("NAME", name, ("CUSTOMER",))
    return None


def read_question(text: str, query_mode: str) -> Reading:
    if query_mode in {"LEXICAL", "DENSE", "HYBRID"}:
        return Reading("TEXT")
    identity = identity_of(text)
    folded = fold(text)
    if query_mode == "GRAPH":
        intent: Intent = "RELATIONSHIP"
    elif query_mode == "LINEAGE":
        intent = "PROVENANCE"
    elif identity is None:
        intent = "TEXT"
    elif any(cue in folded for cue in _RELATIONSHIP_CUES):
        intent = "RELATIONSHIP"
    elif any(cue in folded for cue in _PROVENANCE_CUES):
        intent = "PROVENANCE"
    else:
        intent = "ENTITY"
    return Reading(intent, identity)


__all__ = ["Identity", "Reading", "fold", "identity_of", "read_question"]
