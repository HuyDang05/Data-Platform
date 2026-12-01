"""Business codes (``QH-ORD-…``) for the entities a graph path connects, for display only.

L3-M03 publishes a relation between canonical ``ent_…`` ids; a person reads the order or ticket
code. The code is the identifying field of the curated records behind the entity
(``LIST_ENTITY_RECORDS``, the same public L3-M01 read the structured step uses), read under the
request's own binding and store roles, so it is only shown when the caller may read it.

A label is a convenience, never evidence: it adds no assertion, evidence or citation, and a read
that fails or exceeds its short budget simply leaves the path labelled by its id.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from typing import Any

from .grant import RequestGrant
from .identity import curated_request

LOGGER = logging.getLogger(__name__)
#: entity type -> the curated record field that carries its business code.
CODE_FIELDS = {
    "CUSTOMER": "/customer_code",
    "ORDER": "/order_id",
    "TICKET_COMPLAINT": "/ticket_id",
}
MAX_LABELED = 20
RECORDS_PER_ENTITY = 5
#: Labels are read in parallel; a cold curated read can take several seconds under load.
LABEL_TIMEOUT_SECONDS = 8.0


class EntityLabeler:
    def __init__(self, curated_read: Any) -> None:
        self._read = curated_read

    async def labels(
        self, grant: RequestGrant, entities: Iterable[tuple[str, str, str]]
    ) -> dict[str, str]:
        """``(scope_key, entity_id, entity_type)`` -> ``{entity_id: business code}``."""
        if not grant.store_roles.curated:
            return {}
        wanted: dict[str, tuple[str, str]] = {}
        for scope, entity_id, entity_type in entities:
            if entity_type in CODE_FIELDS and scope in grant.bindings and entity_id:
                wanted.setdefault(entity_id, (scope, entity_type))
        tasks = [
            self._label(grant, scope, entity_id, entity_type)
            for entity_id, (scope, entity_type) in list(wanted.items())[:MAX_LABELED]
        ]
        if not tasks:
            return {}
        found = await asyncio.gather(*tasks)
        labels = {entity_id: code for entity_id, code, _reason in found if code}
        skipped = sorted({reason for _id, code, reason in found if not code})
        LOGGER.info(
            "l4_path_labels requested=%d labelled=%d skipped=%s",
            len(tasks),
            len(labels),
            ",".join(skipped) or "-",
        )
        return labels

    async def _label(
        self, grant: RequestGrant, scope: str, entity_id: str, entity_type: str
    ) -> tuple[str, str | None, str]:
        """``(entity_id, code or None, safe reason)``; each read has its own short budget."""
        try:
            if grant.bindings[scope].store_projection_versions.get("L3-M01") is None:
                return entity_id, None, "NO_CURATED_PROJECTION"
            request = curated_request(
                grant,
                scope,
                {"query_kind": "LIST_ENTITY_RECORDS", "entity_id": entity_id},
                RECORDS_PER_ENTITY,
            )
            response = await asyncio.wait_for(
                asyncio.to_thread(self._read.read, request), LABEL_TIMEOUT_SECONDS
            )
        except TimeoutError:
            return entity_id, None, "TIMEOUT"
        except Exception as error:  # a label never fails the answer; the type names the cause
            return entity_id, None, type(error).__name__
        if response.status != "OK":
            return entity_id, None, f"STATUS_{response.status}"
        code = code_of(response.items, CODE_FIELDS[entity_type])
        return entity_id, code, "OK" if code else "NO_CODE_FIELD"


def code_of(items: Iterable[Any], field_path: str) -> str | None:
    """The first VALID text value of ``field_path`` among curated records (masked → none)."""
    for item in items:
        body = item.body
        if getattr(body, "item_type", None) != "CURATED_RECORD":
            continue
        field = body.fields.get(field_path)
        if field is None or field.state != "VALID":
            continue
        value = field.value.value
        if isinstance(value, str) and value.strip():
            return value.strip()[:64]
    return None


def label_paths(results: list[dict[str, Any]], labels: dict[str, str]) -> None:
    """Add ``label`` next to each labelled endpoint of the PATH results (in place)."""
    for result in results:
        if result.get("result_type") != "PATH":
            continue
        payload = result["payload"]
        for end in ("source", "target"):
            node = payload.get(end)
            if isinstance(node, dict) and node.get("stable_id") in labels:
                node["label"] = labels[node["stable_id"]]


def path_endpoints(results: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    endpoints: list[tuple[str, str, str]] = []
    for result in results:
        if result.get("result_type") != "PATH":
            continue
        for end in ("source", "target"):
            node = result["payload"].get(end) or {}
            endpoints.append(
                (
                    str(result.get("scope_key") or ""),
                    str(node.get("stable_id") or ""),
                    str(node.get("entity_type") or ""),
                )
            )
    return endpoints


__all__ = [
    "CODE_FIELDS",
    "EntityLabeler",
    "code_of",
    "label_paths",
    "path_endpoints",
]
