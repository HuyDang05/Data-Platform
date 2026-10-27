"""Domain-separated deterministic identifiers for extraction artifacts."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping

from .canonicalization import canonical_json

DOMAINS = {
    "source": "L2-M03-SOURCE-V1",
    "raw": "L2-M03-RAW-FILE-V1",
    "parser": "L2-M03-PARSER-POLICY-V1",
    "document": "L2-M03-DOCUMENT-VERSION-V1",
    "locator": "L2-M03-CITATION-LOCATOR-V1",
    "element": "L2-M03-DOCUMENT-ELEMENT-V1",
    "unit": "L2-M03-PARSER-UNIT-V1",
    "root": "L2-M03-SEALED-ROOT-V1",
    "status": "L2-M03-STATUS-V1",
}


def digest(domain: str, value: object) -> str:
    if domain not in DOMAINS.values():
        raise ValueError("unregistered M03 identity domain")
    return hashlib.sha256(domain.encode() + b"\0" + canonical_json(value)).hexdigest()


def source_binding_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["source"], value)


def raw_file_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["raw"], value)


def parser_policy_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["parser"], value)


def document_version_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["document"], value)


def locator_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["locator"], value)


def element_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["element"], value)


def unit_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["unit"], value)


def root_checksum(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["root"], value)


def status_id(value: Mapping[str, object]) -> str:
    return digest(DOMAINS["status"], value)


__all__ = [
    "DOMAINS",
    "digest",
    "document_version_id",
    "element_id",
    "locator_id",
    "parser_policy_id",
    "raw_file_id",
    "root_checksum",
    "source_binding_id",
    "status_id",
    "unit_id",
]
