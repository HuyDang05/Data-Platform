"""Bounded group routing for exact M04-resolved materialization pages.

M01 keeps M04/M05/M06 groups; M02 receives exactly the M07 ``CHUNK_SETS``/``EMBEDDING_SETS``
entries. Routing never selects a manifest head; it only dispatches an already-exact route.
"""

from collections.abc import Callable, Mapping
from typing import Literal

from data_platform.layer3.curated_store.public.v1 import (
    CuratedWritePortV1,
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)

_GROUP_OWNER = {
    "NORMALIZED_RECORDS": "L2-M04",
    "NORMALIZED_TEXT": "L2-M04",
    "ENTITY_RESOLUTION": "L2-M05",
    "SEMANTIC_ARTIFACTS": "L2-M06",
}
VECTOR_GROUPS = frozenset({"CHUNK_SETS", "EMBEDDING_SETS"})
_MODULE_FOR_GROUP: dict[str, Literal["L3-M01", "L3-M02"]] = {
    **dict.fromkeys(_GROUP_OWNER, "L3-M01"),
    **dict.fromkeys(VECTOR_GROUPS, "L3-M02"),
}


def owning_module(group_kind: str) -> Literal["L3-M01", "L3-M02"]:
    """Layer 3 module that materializes one M08 group; unknown groups fail closed."""
    try:
        return _MODULE_FOR_GROUP[group_kind]
    except KeyError as error:
        raise ValueError("manifest group has no Layer 3 owner") from error


class MaterializationRouter:
    def __init__(
        self,
        writer: CuratedWritePortV1,
        *,
        on_result: Callable[[CuratedWriteResultV1], None] | None = None,
    ) -> None:
        self._writer = writer
        self._on_result = on_result

    def materialize(self, request: CuratedWriteRequestV1) -> CuratedWriteResultV1:
        if len(request.items) > 500:
            raise ValueError("materialization page exceeds 500 items")
        if _GROUP_OWNER[request.group_kind] != request.producer_module:
            raise ValueError("materialization group is routed to the wrong producer")
        result = self._writer.write(request)
        if self._on_result is not None:
            self._on_result(result)
        return result


class VectorMaterializationDispatcher:
    """Send an exact M04 vector route to the M02 worker entry point (enqueue or direct run)."""

    def __init__(self, submit: Callable[[Mapping[str, object]], object]) -> None:
        self._submit = submit

    def dispatch(self, route_message: Mapping[str, object]) -> object:
        group = str(route_message.get("group_kind"))
        if owning_module(group) != "L3-M02" or route_message.get("producer_module") != "L2-M07":
            raise ValueError("only L2-M07 CHUNK_SETS/EMBEDDING_SETS routes go to L3-M02")
        return self._submit(route_message)


class GraphMaterializationDispatcher:
    """Send only exact M04 graph routes for M05/M06 to the M03 worker."""

    def __init__(self, submit: Callable[[Mapping[str, object]], object]) -> None:
        self._submit = submit

    def dispatch(self, route_message: Mapping[str, object]) -> object:
        group = str(route_message.get("group"))
        producer = route_message.get("producer_module")
        allowed = {
            "ENTITY_RESOLUTION": "L2-M05",
            "SEMANTIC_ENRICHMENT": "L2-M06",
        }
        if allowed.get(group) != producer:
            raise ValueError("only exact M05/M06 graph routes go to L3-M03")
        required = {
            "organization_id",
            "route_id",
            "scope_key",
            "manifest_id",
            "manifest_version",
            "manifest_checksum",
            "artifact_id",
            "artifact_version",
            "artifact_checksum",
            "owner_root",
            "reference_receipt_id",
            "reference_receipt_checksum",
        }
        if any(route_message.get(name) is None for name in required):
            raise ValueError("graph route is not exact")
        return self._submit(route_message)


class MetadataAuthorityRouter:
    """Route exact M04 decisions to one of the existing M01/M02/M03 materializers.

    M04 owns scheduling and checkpoints only. It deliberately has no storage writer of its own.
    """

    def __init__(
        self,
        *,
        curated: Callable[[Mapping[str, object]], object],
        vector: Callable[[Mapping[str, object]], object],
        graph: Callable[[Mapping[str, object]], object],
    ) -> None:
        self._curated = curated
        self._vector = vector
        self._graph = graph

    def dispatch(self, route_message: Mapping[str, object]) -> object:
        target = route_message.get("target_module")
        if target == "L3-M01":
            return self._curated(route_message)
        if target == "L3-M02":
            return self._vector(route_message)
        if target == "L3-M03":
            return self._graph(route_message)
        raise ValueError("M04 route must target exactly one existing Layer 3 materializer")


__all__ = [
    "VECTOR_GROUPS",
    "GraphMaterializationDispatcher",
    "MaterializationRouter",
    "MetadataAuthorityRouter",
    "VectorMaterializationDispatcher",
    "owning_module",
]
