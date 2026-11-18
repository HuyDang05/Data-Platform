"""Tenant-scoped read models of M07 results (metadata, text and citations; no vectors)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ...ports.pipeline import StoreUnitOfWorkFactory
from ..commands.build_embedding_sets import CURRENT_DOC, CURRENT_SET

_HIDDEN = frozenset({"lexical"})


def chunk_projection(row: dict[str, Any], *, full: bool = False) -> dict[str, Any]:
    chunk = row.get("chunk", {})
    projected = {
        "chunk_id": chunk.get("artifact_id"),
        "chunk_set_id": row.get("chunk_set_id"),
        "ordinal": chunk.get("ordinal"),
        "input_mode": chunk.get("input_mode"),
        "document": row.get("document"),
        "token_count": chunk.get("token_count"),
        "context_token_count": chunk.get("context_token_count"),
        "under_min_reason": chunk.get("under_min_reason"),
        "oversized": chunk.get("oversized"),
        "content_state": chunk.get("content_state"),
        "section_path": chunk.get("section_path"),
        "labels": row.get("labels"),
        "stats": row.get("stats"),
        "line_range": _line_range(row.get("lines", ())),
        "text": row.get("text"),
        "header": row.get("header"),
    }
    if full:
        projected.update(
            {
                "lines": row.get("lines", []),
                "citation_segments": [
                    {
                        "start": segment["render_start_cp"],
                        "end": segment["render_end_cp_exclusive"],
                        "kind": segment["kind"],
                        "element_id": (segment.get("source_span_ref") or {}).get("object_id"),
                    }
                    for segment in (row.get("citation_map") or {}).get("segments", ())
                ],
                "citation_coverage_bp": (row.get("citation_map") or {}).get("citation_coverage_bp"),
                "semantic_dependencies": row.get("semantic_dependencies", []),
                "contract": chunk,
                "lexical_terms": len((row.get("lexical") or {}).get("terms", {})),
            }
        )
    return projected


def _line_range(lines: Sequence[dict[str, Any]]) -> list[int] | None:
    numbers = [int(item["line_number"]) for item in lines if item.get("role") == "PRIMARY"]
    return [min(numbers), max(numbers)] if numbers else None


class ReadChunkingResults:
    def __init__(self, uow_factory: StoreUnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def effects(self, organization_id: str, effect_keys: Sequence[str]) -> dict[str, Any]:
        if not effect_keys:
            return {}
        with self._uow_factory() as uow:
            return uow.store.get_many("effects", organization_id, tuple(effect_keys))

    def current_documents(self, organization_id: str) -> dict[str, Any]:
        with self._uow_factory() as uow:
            return uow.store.list_prefixed("checkpoints", organization_id, CURRENT_DOC)

    def chunk_sets(self, organization_id: str, chunk_set_ids: Sequence[str]) -> dict[str, Any]:
        if not chunk_set_ids:
            return {}
        with self._uow_factory() as uow:
            return uow.store.get_many("chunk_sets", organization_id, tuple(chunk_set_ids))

    def exclusions(self, organization_id: str, chunk_set_id: str) -> list[dict[str, Any]]:
        with self._uow_factory() as uow:
            rows = uow.store.list_prefixed("exclusions", organization_id, f"{chunk_set_id}:")
        return [
            {
                "line_number": value.get("line_number"),
                "reason_code": value.get("reason_code"),
                "element_id": identity.split(":", 1)[-1],
                "character_count": (value.get("exclusion") or {}).get("character_count"),
            }
            for identity, value in sorted(
                rows.items(), key=lambda item: item[1].get("line_number", 0)
            )
        ]

    def chunks(
        self, organization_id: str, chunk_ids: Sequence[str], *, full: bool = False
    ) -> dict[str, dict[str, Any]]:
        if not chunk_ids:
            return {}
        with self._uow_factory() as uow:
            rows = uow.store.get_many("chunks", organization_id, tuple(chunk_ids))
        return {key: chunk_projection(value, full=full) for key, value in rows.items()}

    def embedding_sets(self, organization_id: str) -> dict[str, Any]:
        with self._uow_factory() as uow:
            pointers = uow.store.list_prefixed("checkpoints", organization_id, CURRENT_SET)
            descriptors = uow.store.get_many(
                "descriptors",
                organization_id,
                tuple(f"embedding-set:{value['embedding_set_id']}" for value in pointers.values()),
            )
        result: dict[str, Any] = {}
        for identity, pointer in pointers.items():
            kind = identity.removeprefix(CURRENT_SET)
            stored = descriptors.get(f"embedding-set:{pointer['embedding_set_id']}") or {}
            result[kind] = {
                **(stored.get("descriptor") or {}),
                "terms": stored.get("terms"),
            }
        return result

    def counts(self, organization_id: str) -> dict[str, int]:
        with self._uow_factory() as uow:
            return {
                "chunk_sets": uow.store.count("chunk_sets", organization_id),
                "chunks": uow.store.count("chunks", organization_id),
                "exclusions": uow.store.count("exclusions", organization_id),
                "documents": uow.store.count("checkpoints", organization_id, CURRENT_DOC),
            }


__all__ = ["ReadChunkingResults", "chunk_projection"]
