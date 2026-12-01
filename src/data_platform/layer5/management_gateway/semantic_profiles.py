"""Enriched profiles: everything M05 and M06 know about one entity or one document.

A profile is a read-only projection assembled from three existing sources:

* the M05 explorer index (entities, golden values, typed relations, mentions
  with the document line they were read from);
* the M06 artifact heads, indexed by subject / object / source M04 batch;
* the M01 workflow (which M04 batch belongs to which file).

Nothing here decides anything: every value shown is an M06 artifact with its
own disposition, score, processors and evidence quote.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

# Projected artifact loader: artifact ids -> projections (same shape as the list API).
Loader = Callable[[list[str]], list[dict[str, Any]]]

_DOCUMENT_FAMILIES = ("document.type", "document.topic", "document.claim", "document.summary")
_PROFILE_ENTITY_TYPES = {"CUSTOMER", "ORDER", "TICKET_COMPLAINT"}
_MAX_DOCUMENTS = 25
_MAX_RELATED = 60


@dataclass(slots=True)
class HeadIndex:
    """M06 heads grouped for profile reads."""

    count: int
    by_subject: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    by_object: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    documents_by_asset: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


def build_head_index(
    rows: Iterable[dict[str, Any]], batch_assets: dict[str, str], count: int
) -> HeadIndex:
    """Group heads; document-level heads are placed on their file via the M04 batch."""
    by_subject: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_object: dict[str, list[dict[str, Any]]] = defaultdict(list)
    documents: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        subject = row.get("subject_id")
        if subject:
            by_subject[str(subject)].append(row)
        target = row.get("object_id")
        if target:
            by_object[str(target)].append(row)
        key = str(row.get("semantic_key") or "")
        if key.startswith(_DOCUMENT_FAMILIES):
            asset = batch_assets.get(str(row.get("source_batch_id") or ""))
            if asset:
                documents[asset].append(row)
    return HeadIndex(count, dict(by_subject), dict(by_object), dict(documents))


def _family(semantic_key: str) -> str:
    for family in _DOCUMENT_FAMILIES:
        if semantic_key == family or semantic_key.startswith(family + "."):
            return family
    return semantic_key


def document_block(
    asset_id: str,
    name: str,
    rows: list[dict[str, Any]],
    load: Loader,
) -> dict[str, Any]:
    """Type, topics, claims and summary of one file, each an M06 artifact."""
    ordered = sorted(rows, key=lambda row: str(row.get("semantic_key")))
    projections = load([str(row["artifact_id"]) for row in ordered])
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in projections:
        grouped[_family(str(item.get("semantic_key") or ""))].append(item)
    accepted = sum(item.get("disposition") == "ACCEPTED" for item in projections)
    return {
        "asset_id": asset_id,
        "document_name": name,
        "document_type": next(iter(grouped.get("document.type", [])), None),
        "topics": grouped.get("document.topic", []),
        "claims": grouped.get("document.claim", []),
        "summary": next(iter(grouped.get("document.summary", [])), None),
        "artifacts": len(projections),
        "accepted": accepted,
        # a rejected result is settled: it is not waiting for anyone
        "review_required": sum(
            item.get("disposition") == "REVIEW_REQUIRED" for item in projections
        ),
    }


def _card(entity: Any) -> dict[str, Any]:
    return {
        "entity_id": entity.entity_id,
        "entity_type": entity.entity_type,
        "title": entity.title,
        "subtitle": entity.subtitle,
        "sources": list(entity.sources),
    }


def _mentions_of(index: Any, entity_id: str) -> list[tuple[str, Any]]:
    """(mention entity id, mention entity) for every document mention linked to an entity."""
    found: list[tuple[str, Any]] = []
    for item in index.relations.get(entity_id, []):
        other = index.entities.get(item["other"])
        if (
            other is not None
            and item["type"] == "MENTIONS"
            and other.entity_type == ("DOCUMENT_MENTION")
        ):
            found.append((other.entity_id, other))
    return found


def _mention_lines(index: Any, mention: Any) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for member_id in mention.member_ids:
        member = index.members.get(member_id)
        if member is None or member.asset_id is None:
            continue
        element = index.elements.get(str(member.element_id)) or {}
        lines.append(
            {
                "asset_id": member.asset_id,
                "identifier": next(
                    (value for role, value in member.values.items() if role != "MENTION_KEY"),
                    None,
                ),
                "aliases": [
                    value
                    for role, values in member.references.items()
                    if role != "MENTION_KEY"
                    for value in values[1:]
                ],
                "line": element.get("reading_order", member.reading_order),
                "text": element.get("text"),
            }
        )
    return lines


def entity_profile(
    index: Any,
    entity_id: str,
    heads: HeadIndex,
    load: Loader,
    asset_names: dict[str, str],
) -> dict[str, Any] | None:
    entity = index.entities.get(entity_id)
    if entity is None:
        return None
    own = heads.by_subject.get(entity_id, [])
    facts = [row for row in own if not str(row.get("semantic_key", "")).startswith("relation.")]
    # Relation claims keyed by the entity on the other side (OUT: object, IN: subject).
    relation_rows: dict[str, dict[str, Any]] = {}
    for row in own:
        if str(row.get("semantic_key", "")).startswith("relation.") and row.get("object_id"):
            relation_rows[str(row["object_id"])] = row
    for row in heads.by_object.get(entity_id, []):
        if str(row.get("semantic_key", "")).startswith("relation.") and row.get("subject_id"):
            relation_rows.setdefault(str(row["subject_id"]), row)
    related: list[dict[str, Any]] = []
    neighbours: list[Any] = []
    for item in index.relations.get(entity_id, [])[:_MAX_RELATED]:
        other = index.entities.get(item["other"])
        if other is None or other.entity_type == "DOCUMENT_MENTION":
            continue
        neighbours.append(other)
        relation_row = relation_rows.get(other.entity_id)
        other_facts = [
            row
            for row in heads.by_subject.get(other.entity_id, [])
            if not str(row.get("semantic_key", "")).startswith("relation.")
        ]
        related.append(
            {
                "relation_type": item["type"],
                "direction": item["direction"],
                "entity": {**_card(other), "golden": other.golden},
                "relation_artifact": relation_row,
                "facts": other_facts,
            }
        )

    # Documents that mention the entity itself or a directly related order/ticket.
    via: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for holder in (entity, *neighbours):
        for _, mention in _mentions_of(index, holder.entity_id):
            for line in _mention_lines(index, mention):
                via[line["asset_id"]].append(
                    {
                        **line,
                        "via_entity": _card(holder),
                        "direct": holder.entity_id == entity_id,
                    }
                )
    documents = []
    for asset_id in sorted(via)[:_MAX_DOCUMENTS]:
        block = document_block(
            asset_id,
            asset_names.get(asset_id, asset_id),
            heads.documents_by_asset.get(asset_id, []),
            load,
        )
        block["mentions"] = via[asset_id]
        documents.append(block)

    # One round trip for every artifact the page shows.
    wanted = [str(row["artifact_id"]) for row in facts]
    for entry in related:
        if entry["relation_artifact"] is not None:
            wanted.append(str(entry["relation_artifact"]["artifact_id"]))
        wanted.extend(str(row["artifact_id"]) for row in entry["facts"])
    loaded = {str(item["artifact_id"]): item for item in load(wanted)}
    for entry in related:
        row = entry["relation_artifact"]
        entry["relation_artifact"] = None if row is None else loaded.get(str(row["artifact_id"]))
        entry["facts"] = [
            loaded[str(row["artifact_id"])]
            for row in entry["facts"]
            if str(row["artifact_id"]) in loaded
        ]
    return {
        "kind": "ENTITY",
        "entity": {**_card(entity), "golden": entity.golden},
        "facts": [
            loaded[str(row["artifact_id"])] for row in facts if str(row["artifact_id"]) in loaded
        ],
        "related": sorted(
            related, key=lambda item: (item["relation_type"], item["entity"]["title"] or "")
        ),
        "documents": documents,
    }


def document_profile(
    index: Any | None,
    asset_id: str,
    heads: HeadIndex,
    load: Loader,
    asset_names: dict[str, str],
) -> dict[str, Any] | None:
    rows = heads.documents_by_asset.get(asset_id, [])
    if not rows and asset_id not in asset_names:
        return None
    block = document_block(asset_id, asset_names.get(asset_id, asset_id), rows, load)
    mentions: list[dict[str, Any]] = []
    if index is not None:
        for entity in index.entities.values():
            if entity.entity_type != "DOCUMENT_MENTION":
                continue
            lines = [line for line in _mention_lines(index, entity) if line["asset_id"] == asset_id]
            if not lines:
                continue
            linked = [
                _card(index.entities[item["other"]])
                for item in index.relations.get(entity.entity_id, [])
                if item["type"] == "MENTIONS" and item["other"] in index.entities
            ]
            for line in lines:
                mentions.append({**line, "linked": linked})
    mentions.sort(key=lambda item: (item.get("line") or 0, str(item.get("identifier"))))
    return {"kind": "DOCUMENT", "document": block, "mentions": mentions}


def search(
    index: Any | None, asset_names: dict[str, str], query: str, limit: int = 12
) -> list[dict[str, Any]]:
    needle = query.strip().casefold()
    if not needle:
        return []
    found: list[dict[str, Any]] = []
    for asset_id, name in sorted(asset_names.items(), key=lambda item: item[1]):
        if needle in name.casefold():
            found.append(
                {"kind": "DOCUMENT", "id": asset_id, "title": name, "subtitle": "Tài liệu"}
            )
    if index is not None:
        for entity_id in index.order:
            entity = index.entities[entity_id]
            if entity.entity_type in _PROFILE_ENTITY_TYPES and needle in entity.search:
                found.append(
                    {
                        "kind": "ENTITY",
                        "id": entity_id,
                        "title": entity.title,
                        "subtitle": entity.subtitle,
                        "entity_type": entity.entity_type,
                    }
                )
            if len(found) >= limit * 2:
                break
    return found[:limit]


__all__ = [
    "HeadIndex",
    "build_head_index",
    "document_block",
    "document_profile",
    "entity_profile",
    "search",
]
