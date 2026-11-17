"""Read model that explains L2-M05 output to operators.

M05 persists evidence-bound contracts: member versions, canonical snapshots
whose attributes point at evidence checksums, candidate decisions and typed
relations.  None of those are readable as "who is this customer, which source
records were merged, why, and what is linked to it".  This module joins them
once (in the background, per organization) with the M04 records and the PDF
text the members came from, and serves that joined view from memory.
"""

from __future__ import annotations

import json
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from data_platform.layer5.management_gateway.normalized_output_preview import display_value

#: Roles whose value names the entity in lists, per entity type.
_TITLE_ROLES: dict[str, tuple[str, ...]] = {
    "CUSTOMER": ("NAME", "TRUSTED_IDENTIFIER", "EMAIL", "PHONE"),
    "ORDER": ("TRUSTED_IDENTIFIER",),
    "TICKET_COMPLAINT": ("TRUSTED_IDENTIFIER",),
    "DOCUMENT_MENTION": (
        "CUSTOMER_REFERENCE",
        "ORDER_REFERENCE",
        "TICKET_NUMBER",
        "EMAIL",
        "PHONE",
        "MENTION_KEY",
    ),
}
_SUBTITLE_ROLES: dict[str, tuple[str, ...]] = {
    "CUSTOMER": ("TRUSTED_IDENTIFIER",),
    "ORDER": ("CUSTOMER_REFERENCE", "NAME"),
    "TICKET_COMPLAINT": ("CUSTOMER_REFERENCE",),
    "DOCUMENT_MENTION": (),
}
_LIST_LIMIT = 200
_STALE_CHECK_SECONDS = 60


@dataclass(slots=True)
class ExplorerAsset:
    asset_id: str
    display_name: str
    source_display_name: str
    data_kind: str | None
    records: int | None
    artifact: Any | None


@dataclass(slots=True)
class ExplorerSources:
    """What the gateway knows about the cohort that M05 consumed."""

    assets: dict[str, ExplorerAsset]
    read_outputs: Callable[[Any], Iterator[Any]]
    out_of_scope: dict[str, int] = field(default_factory=dict)
    out_of_scope_by_asset: dict[str, dict[str, int]] = field(default_factory=dict)


@dataclass(slots=True)
class _Member:
    member_id: str
    entity_type: str
    asset_id: str | None
    source_id: str | None
    mention_type: str | None
    element_id: str | None
    reading_order: int | None
    output_checksum: str
    values: dict[str, str]
    states: dict[str, str]
    evidence: dict[str, str]
    references: dict[str, list[str]]


@dataclass(slots=True)
class _Entity:
    entity_id: str
    entity_type: str
    version: int
    member_ids: list[str]
    golden: list[dict[str, Any]]
    title: str
    subtitle: str | None
    search: str
    sources: list[str]


@dataclass(slots=True)
class _Index:
    built_at: datetime
    signature: tuple[int, ...]
    members: dict[str, _Member]
    entities: dict[str, _Entity]
    entity_of: dict[str, str]
    relations: dict[str, list[dict[str, Any]]]
    linking: dict[str, list[dict[str, Any]]]
    near_misses: dict[str, list[dict[str, Any]]]
    reviews: list[dict[str, Any]]
    review_entities: set[str]
    records: dict[str, dict[str, Any]]
    elements: dict[str, dict[str, Any]]
    assets: dict[str, ExplorerAsset]
    summary: dict[str, Any]
    order: list[str]


@dataclass(slots=True)
class _Build:
    state: str = "IDLE"
    stage: str = ""
    done: int = 0
    total: int = 0
    error: str | None = None
    started_at: float = 0.0
    last_check: float = 0.0
    thread: threading.Thread | None = None


def _raw(store: Any, collection: str, organization_id: str) -> tuple[Any, ...]:
    reader = getattr(store, "list_raw_collection", None)
    if callable(reader):
        return tuple(reader(collection, organization_id))
    return tuple(
        item.model_dump(mode="json") if hasattr(item, "model_dump") else item
        for item in store.list_collection(collection, organization_id, limit=1_000_000)
    )


def _first(values: dict[str, str], roles: Iterable[str]) -> str | None:
    return next((values[role] for role in roles if values.get(role)), None)


class EntityExplorer:
    """Background-built, per-organization joined view of the M05 output."""

    def __init__(
        self,
        resolution_runtime: Any,
        sources: Callable[[str], ExplorerSources],
    ) -> None:
        self._runtime = resolution_runtime
        self._sources = sources
        self._indexes: dict[str, _Index] = {}
        self._builds: dict[str, _Build] = defaultdict(_Build)
        self._lock = threading.Lock()

    # -- lifecycle ------------------------------------------------------
    def _signature(self, organization_id: str) -> tuple[int, ...]:
        with self._runtime.uow_factory() as uow:
            counter = getattr(uow.store, "count_collection", None)
            if not callable(counter):
                return (0,)
            return tuple(
                int(counter(name, organization_id))
                for name in ("members", "entity_heads", "relations", "decisions")
            )

    def status(self, organization_id: str) -> dict[str, Any]:
        """Start (or refresh) the build when needed and report its state."""
        with self._lock:
            build = self._builds[organization_id]
            index = self._indexes.get(organization_id)
            now = time.monotonic()
            stale = False
            if build.state != "BUILDING" and now - build.last_check > _STALE_CHECK_SECONDS:
                build.last_check = now
                try:
                    stale = index is None or self._signature(organization_id) != index.signature
                except Exception:  # a transient database error must not break the page
                    stale = index is None
            if stale and build.state != "BUILDING":
                build.state, build.stage, build.done, build.total = "BUILDING", "Khởi động", 0, 7
                build.error, build.started_at = None, now
                build.thread = threading.Thread(
                    target=self._build, args=(organization_id,), daemon=True
                )
                build.thread.start()
            return {
                "state": "READY" if index is not None else build.state,
                "refreshing": index is not None and build.state == "BUILDING",
                "stage": build.stage,
                "done": build.done,
                "total": build.total,
                "error": build.error,
                "elapsed_seconds": round(now - build.started_at) if build.started_at else 0,
                "built_at": None if index is None else index.built_at.isoformat(),
            }

    def _index(self, organization_id: str) -> _Index | None:
        self.status(organization_id)
        return self._indexes.get(organization_id)

    def _progress(self, organization_id: str, stage: str, done: int) -> None:
        build = self._builds[organization_id]
        build.stage, build.done = stage, done

    def _build(self, organization_id: str) -> None:
        build = self._builds[organization_id]
        try:
            index = self._load(organization_id)
        except Exception as error:  # surfaced to the operator, never raised in a thread
            with self._lock:
                build.state, build.error = "ERROR", f"{type(error).__name__}: {error}"[:500]
            return
        with self._lock:
            self._indexes[organization_id] = index
            build.state, build.stage, build.done = "READY", "Hoàn tất", build.total

    # -- loading ----------------------------------------------------------
    def _load(self, organization_id: str) -> _Index:
        signature = self._signature(organization_id)
        self._progress(organization_id, "Đọc hồ sơ thành viên", 1)
        content_store = self._runtime.content_store
        with self._runtime.uow_factory() as uow:
            profiles = _raw(uow.store, "member_profiles", organization_id)
        members: dict[str, _Member] = {}
        for stored in profiles:
            member = stored["member"]
            body = json.loads(content_store.read(organization_id, stored["content_checksum"]))
            members[member["member_version_id"]] = _Member(
                member_id=member["member_version_id"],
                entity_type=str(member["entity_type"]),
                asset_id=member.get("asset_id"),
                source_id=member.get("source_id"),
                mention_type=member.get("mention_type"),
                element_id=member.get("document_element_id"),
                reading_order=member.get("document_reading_order"),
                output_checksum=member["normalized_output_checksum"],
                values=dict(body.get("values", {})),
                states=dict(body.get("states", {})),
                evidence=dict(body.get("evidence", {})),
                references={key: list(items) for key, items in body.get("references", {}).items()},
            )
        self._progress(organization_id, "Đọc thực thể", 2)
        with self._runtime.uow_factory() as uow:
            heads = _raw(uow.store, "entity_heads", organization_id)
        self._progress(organization_id, "Đọc quan hệ và quyết định", 3)
        with self._runtime.uow_factory() as uow:
            relations = _raw(uow.store, "relations", organization_id)
            decisions = _raw(uow.store, "decisions", organization_id)
            candidates = _raw(uow.store, "candidates", organization_id)
            requirements = _raw(uow.store, "review_requirements", organization_id)
        self._progress(organization_id, "Đọc nguồn dữ liệu của cohort", 4)
        sources = self._sources(organization_id)
        self._progress(organization_id, "Đọc bản ghi M04 và văn bản PDF", 5)
        records, elements = self._source_evidence(members, sources)
        self._progress(organization_id, "Ghép kết quả", 6)
        return self._assemble(
            signature,
            members,
            heads,
            relations,
            decisions,
            candidates,
            requirements,
            records,
            elements,
            sources,
        )

    @staticmethod
    def _source_evidence(
        members: dict[str, _Member], sources: ExplorerSources
    ) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        """The M04 record (or PDF line) each member was built from."""
        wanted_records: dict[str, set[str]] = defaultdict(set)
        wanted_elements: dict[str, set[str]] = defaultdict(set)
        for member in members.values():
            if member.asset_id is None:
                continue
            if member.entity_type == "DOCUMENT_MENTION":
                if member.element_id:
                    wanted_elements[member.asset_id].add(member.element_id)
            else:
                wanted_records[member.asset_id].add(member.output_checksum)
        records: dict[str, dict[str, Any]] = {}
        elements: dict[str, dict[str, Any]] = {}
        for asset_id in sorted(set(wanted_records) | set(wanted_elements)):
            asset = sources.assets.get(asset_id)
            if asset is None or asset.artifact is None:
                continue
            for output in sources.read_outputs(asset.artifact):
                if output.output_checksum in wanted_records.get(asset_id, ()):
                    records[output.output_checksum] = {
                        "fields": {
                            item.canonical_path: {
                                "state": str(item.state),
                                "value": display_value(item.value),
                            }
                            for item in output.fields
                        },
                        "completeness": str(output.completeness),
                    }
                for element in getattr(output, "elements", ()) or ():
                    key = str(element.source_document_element_id or element.element_checksum)
                    if key not in wanted_elements.get(asset_id, ()):
                        continue
                    text = next(
                        (
                            display_value(item.value)
                            for item in element.fields
                            if item.canonical_path == "/text"
                        ),
                        None,
                    )
                    elements[key] = {
                        "text": text if isinstance(text, str) else None,
                        "reading_order": element.reading_order,
                        "document_name": asset.display_name,
                    }
        return records, elements

    def _assemble(
        self,
        signature: tuple[int, ...],
        members: dict[str, _Member],
        heads: tuple[Any, ...],
        relation_rows: tuple[Any, ...],
        decision_rows: tuple[Any, ...],
        candidate_rows: tuple[Any, ...],
        requirement_rows: tuple[Any, ...],
        records: dict[str, dict[str, Any]],
        elements: dict[str, dict[str, Any]],
        sources: ExplorerSources,
    ) -> _Index:
        entities: dict[str, _Entity] = {}
        entity_of: dict[str, str] = {}
        for head in heads:
            member_ids = [item for item in head.get("member_version_ids", []) if item in members]
            if not member_ids:
                continue
            entity_id = str(head["entity_id"])
            for member_id in member_ids:
                entity_of[member_id] = entity_id
            entity_type = str(head["entity_type"])
            golden = self._golden(head.get("attributes", []), [members[i] for i in member_ids])
            values = {item["role"]: str(item["value"]) for item in golden if item["value"]}
            title = _first(values, _TITLE_ROLES.get(entity_type, ())) or entity_id
            subtitle = _first(values, _SUBTITLE_ROLES.get(entity_type, ()))
            searchable = {title, subtitle or ""}
            for member_id in member_ids:
                searchable.update(str(value) for value in members[member_id].values.values())
            entities[entity_id] = _Entity(
                entity_id=entity_id,
                entity_type=entity_type,
                version=int(head.get("snapshot_version", 1)),
                member_ids=member_ids,
                golden=golden,
                title=title,
                subtitle=subtitle,
                search=" ".join(sorted(searchable)).casefold(),
                sources=sorted(
                    {
                        sources.assets[str(members[i].asset_id)].source_display_name
                        for i in member_ids
                        if members[i].asset_id in sources.assets
                    }
                ),
            )

        relations: dict[str, list[dict[str, Any]]] = defaultdict(list)
        relation_counts: Counter[str] = Counter()
        for row in relation_rows:
            source_ref, target_ref = str(row["source_ref"]), str(row["target_ref"])
            if source_ref not in entities or target_ref not in entities:
                continue
            kind = str(row["relation_type"])
            relation_counts[kind] += 1
            relations[source_ref].append({"type": kind, "direction": "OUT", "other": target_ref})
            relations[target_ref].append({"type": kind, "direction": "IN", "other": source_ref})

        candidates = {str(row["candidate_id"]): row for row in candidate_rows}
        linking: dict[str, list[dict[str, Any]]] = defaultdict(list)
        near_misses: dict[str, list[dict[str, Any]]] = defaultdict(list)
        zones: Counter[str] = Counter()
        reasons: Counter[str] = Counter()
        for decision in decision_rows:
            zone = str(decision["decision_zone"])
            codes = [str(item) for item in decision.get("reason_codes", [])]
            zones[zone] += 1
            for code in codes:
                reasons[f"{zone}:{code}"] += 1
            candidate = candidates.get(str(decision["candidate_id"]))
            if candidate is None or candidate.get("candidate_kind") != "SAME_ENTITY":
                continue
            left = str(candidate["left_member_version_id"])
            right = str(candidate["right_member_version_id"])
            if left not in members or right not in members:
                continue
            entry = {
                "zone": zone,
                "reason_codes": codes,
                "score_bp": decision.get("pre_conflict_score_bp"),
                "conflicts": [
                    {"code": item["conflict_code"], "severity": item["severity"]}
                    for item in decision.get("conflicts", [])
                ],
                "matched": self._matched(members[left], members[right]),
                "blocks": [item["block_code"] for item in candidate.get("admitted_by", [])],
            }
            left_entity, right_entity = entity_of.get(left), entity_of.get(right)
            if left_entity is not None and left_entity == right_entity:
                linking[left_entity].append({**entry, "members": [left, right]})
            else:
                for mine, theirs, other in (
                    (left, right, right_entity),
                    (right, left, left_entity),
                ):
                    owner = entity_of.get(mine)
                    if owner is not None and other is not None:
                        near_misses[owner].append(
                            {**entry, "member": mine, "other_member": theirs, "other": other}
                        )

        reviews: list[dict[str, Any]] = []
        review_entities: set[str] = set()
        review_groups: dict[tuple[Any, ...], dict[str, Any]] = {}
        for requirement in requirement_rows:
            ordered = [str(item) for item in requirement.get("ordered_member_version_ids", [])]
            if len(ordered) != 2 or any(item not in members for item in ordered):
                continue
            candidate = candidates.get(str(requirement["candidate_id"]), {})
            sides = [entity_of.get(item) for item in ordered]
            review_entities.update(item for item in sides if item)
            # One decision per entity pair: a customer with several channel
            # profiles yields one requirement per profile for the same pair.
            group_key = (
                tuple(sorted(str(item) for item in sides)),
                candidate.get("candidate_kind"),
                candidate.get("relation_type"),
            )
            if group_key in review_groups:
                review_groups[group_key]["requirement_count"] += 1
                continue
            review_groups[group_key] = {"requirement_count": 1}
            reviews.append(
                {
                    "review_requirement_id": requirement["review_requirement_id"],
                    "candidate_kind": candidate.get("candidate_kind"),
                    "relation_type": candidate.get("relation_type"),
                    "reason_codes": list(requirement.get("reason_codes", [])),
                    "members": ordered,
                    "entities": sides,
                    "matched": self._matched(members[ordered[0]], members[ordered[1]]),
                    "requirement_count": review_groups[group_key],
                }
            )
        for item in reviews:
            item["requirement_count"] = item["requirement_count"]["requirement_count"]

        summary = self._summary(
            members, entities, relations, relation_counts, zones, reasons, reviews, sources
        )
        order = sorted(
            entities,
            key=lambda entity_id: (
                -len(entities[entity_id].member_ids),
                -len({item["type"] for item in relations.get(entity_id, [])}),
                -len(relations.get(entity_id, [])),
                entities[entity_id].title.casefold(),
            ),
        )
        return _Index(
            built_at=datetime.now(UTC),
            signature=signature,
            members=members,
            entities=entities,
            entity_of=entity_of,
            relations=dict(relations),
            linking=dict(linking),
            near_misses=dict(near_misses),
            reviews=reviews,
            review_entities=review_entities,
            records=records,
            elements=elements,
            assets=sources.assets,
            summary=summary,
            order=order,
        )

    @staticmethod
    def _golden(attributes: list[dict[str, Any]], members: list[_Member]) -> list[dict[str, Any]]:
        """Resolve evidence-addressed canonical attributes to readable values."""
        resolved: list[dict[str, Any]] = []
        for attribute in attributes:
            selected = attribute.get("selected_evidence_id")
            path = str(attribute.get("canonical_path") or "")
            for member in members:
                roles = [key for key, value in member.evidence.items() if value == selected]
                if not roles:
                    continue
                # A document mention carries one evidence for both its typed
                # role and its MENTION_KEY; pick the one this path binds.
                keyed = path.endswith("/key")
                role = next((item for item in roles if (item == "MENTION_KEY") == keyed), roles[0])
                distinct = {
                    other.values[role] for other in members if other.values.get(role) is not None
                }
                resolved.append(
                    {
                        "role": role,
                        "canonical_path": attribute.get("canonical_path"),
                        "value": member.values.get(role),
                        "selected_member": member.member_id,
                        "contributors": len(attribute.get("contributor_evidence_ids", [])),
                        "distinct_values": len(distinct),
                        "rule": attribute.get("survivorship_rule_id"),
                    }
                )
                break
        return resolved

    @staticmethod
    def _matched(left: _Member, right: _Member) -> list[dict[str, str]]:
        """Values two members share (role-agnostic: a customer PHONE vs an order PHONE)."""
        right_values: dict[str, list[str]] = defaultdict(list)
        for role, value in right.values.items():
            if role != "MENTION_KEY" and value:
                right_values[value].append(role)
        for role, items in right.references.items():
            for value in items:
                right_values[value].append(role)
        matched: list[dict[str, str]] = []
        seen: set[str] = set()
        candidates = [(role, value) for role, value in left.values.items() if role != "MENTION_KEY"]
        candidates += [(role, value) for role, items in left.references.items() for value in items]
        for role, value in candidates:
            if not value or value in seen or value not in right_values:
                continue
            seen.add(value)
            matched.append(
                {"left_role": role, "right_role": right_values[value][0], "value": value}
            )
        return matched

    @staticmethod
    def _summary(
        members: dict[str, _Member],
        entities: dict[str, _Entity],
        relations: dict[str, list[dict[str, Any]]],
        relation_counts: Counter[str],
        zones: Counter[str],
        reasons: Counter[str],
        reviews: list[dict[str, Any]],
        sources: ExplorerSources,
    ) -> dict[str, Any]:
        members_by_type = Counter(item.entity_type for item in members.values())
        entities_by_type = Counter(item.entity_type for item in entities.values())
        sizes: dict[str, Counter[int]] = defaultdict(Counter)
        for entity in entities.values():
            sizes[entity.entity_type][len(entity.member_ids)] += 1
        per_source: dict[str, dict[str, Any]] = {}
        for asset in sources.assets.values():
            item = per_source.setdefault(
                asset.source_display_name,
                {
                    "source_display_name": asset.source_display_name,
                    "data_kind": asset.data_kind,
                    "assets": 0,
                    "records": 0,
                    "members": 0,
                },
            )
            item["assets"] += 1
            item["records"] += asset.records or 0
        for member in members.values():
            owner = sources.assets.get(member.asset_id or "")
            if owner is not None:
                per_source[owner.source_display_name]["members"] += 1
        mentioned_customers = {
            entity_id
            for entity_id, items in relations.items()
            if entities[entity_id].entity_type != "DOCUMENT_MENTION"
            and any(item["type"] == "MENTIONS" and item["direction"] == "IN" for item in items)
        }
        linked_documents = {
            members[member_id].asset_id
            for entity_id, items in relations.items()
            if entities[entity_id].entity_type == "DOCUMENT_MENTION"
            and any(item["type"] == "MENTIONS" for item in items)
            for member_id in entities[entity_id].member_ids
        }
        merged = {
            entity_type: sum(count for size, count in counter.items() if size > 1)
            for entity_type, counter in sizes.items()
        }
        return {
            "sources": sorted(
                per_source.values(), key=lambda item: str(item["source_display_name"])
            ),
            "members_by_type": dict(members_by_type),
            "entities_by_type": dict(entities_by_type),
            "size_distribution": {
                key: {str(size): count for size, count in sorted(value.items())}
                for key, value in sizes.items()
            },
            "merged_entities_by_type": merged,
            "relations_by_type": dict(relation_counts),
            "decisions_by_zone": dict(zones),
            "decision_reasons": dict(reasons),
            "reviews": len(reviews),
            "review_requirements": sum(int(item["requirement_count"]) for item in reviews),
            "out_of_scope": dict(sources.out_of_scope),
            "out_of_scope_by_asset": {
                (sources.assets[key].display_name if key in sources.assets else key): value
                for key, value in sources.out_of_scope_by_asset.items()
            },
            "cross_source": {
                "entities_mentioned_in_documents": len(mentioned_customers),
                "documents_linked_to_records": len({item for item in linked_documents if item}),
                "multi_source_entities": sum(len(item.sources) > 1 for item in entities.values()),
            },
        }

    # -- projections ------------------------------------------------------
    def _card(self, index: _Index, entity_id: str) -> dict[str, Any]:
        entity = index.entities[entity_id]
        relation_counts = Counter(item["type"] for item in index.relations.get(entity_id, []))
        directed = Counter(
            (item["type"], item["direction"]) for item in index.relations.get(entity_id, [])
        )
        return {
            "entity_id": entity.entity_id,
            "entity_type": entity.entity_type,
            "title": entity.title,
            "subtitle": entity.subtitle,
            "member_count": len(entity.member_ids),
            "sources": entity.sources,
            "assets": sorted(
                {
                    index.assets[str(index.members[i].asset_id)].display_name
                    for i in entity.member_ids
                    if index.members[i].asset_id in index.assets
                }
            ),
            "relation_counts": dict(relation_counts),
            "relation_summary": [
                {"type": kind, "direction": direction, "count": count}
                for (kind, direction), count in sorted(directed.items())
            ],
            "in_review": entity_id in index.review_entities,
            "version": entity.version,
        }

    def _member(self, index: _Index, member_id: str) -> dict[str, Any]:
        member = index.members[member_id]
        asset = index.assets.get(member.asset_id or "")
        projected: dict[str, Any] = {
            "member_id": member.member_id,
            "entity_type": member.entity_type,
            "source_display_name": None if asset is None else asset.source_display_name,
            "asset_display_name": None if asset is None else asset.display_name,
            "values": member.values,
            "states": member.states,
            "references": member.references,
        }
        if member.entity_type == "DOCUMENT_MENTION":
            element = index.elements.get(member.element_id or "", {})
            projected["mention"] = {
                "mention_type": member.mention_type,
                "document_name": element.get("document_name")
                or (None if asset is None else asset.display_name),
                "reading_order": member.reading_order,
                "text": element.get("text"),
                "value": _first(member.values, _TITLE_ROLES["DOCUMENT_MENTION"]),
            }
        else:
            projected["record"] = index.records.get(member.output_checksum)
        return projected

    def summary(self, organization_id: str) -> dict[str, Any]:
        status = self.status(organization_id)
        index = self._indexes.get(organization_id)
        if index is None:
            return {"status": status}
        showcase = self._showcase(index)
        return {"status": status, **index.summary, "showcase": showcase}

    def _showcase(self, index: _Index) -> list[dict[str, Any]]:
        """Representative entities that show cross-record and cross-source linking."""
        picks: list[str] = []

        def best(predicate: Callable[[str], bool]) -> None:
            for entity_id in index.order:
                if entity_id not in picks and predicate(entity_id):
                    picks.append(entity_id)
                    return

        def types(entity_id: str) -> set[str]:
            return {item["type"] for item in index.relations.get(entity_id, [])}

        best(
            lambda e: (
                index.entities[e].entity_type == "CUSTOMER"
                and len(index.entities[e].member_ids) > 1
                and {"MENTIONS", "PLACED", "RAISED_BY"} <= types(e)
            )
        )
        best(
            lambda e: (
                index.entities[e].entity_type == "CUSTOMER" and {"MENTIONS", "PLACED"} <= types(e)
            )
        )
        best(
            lambda e: (
                index.entities[e].entity_type == "CUSTOMER"
                and len(index.entities[e].member_ids) >= 3
            )
        )
        best(lambda e: index.entities[e].entity_type == "ORDER" and "CONCERNS_ORDER" in types(e))
        return [self._card(index, entity_id) for entity_id in picks]

    def entities(
        self,
        organization_id: str,
        *,
        entity_type: str | None = None,
        query: str | None = None,
        facet: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        status = self.status(organization_id)
        index = self._indexes.get(organization_id)
        if index is None:
            return {"status": status, "items": [], "total": 0, "next_offset": None}
        needle = (query or "").strip().casefold()
        matched: list[str] = []
        for entity_id in index.order:
            entity = index.entities[entity_id]
            if entity_type and entity.entity_type != entity_type:
                continue
            if needle and needle not in entity.search:
                continue
            if facet == "merged" and len(entity.member_ids) < 2:
                continue
            if facet == "in_documents" and not any(
                item["type"] == "MENTIONS" for item in index.relations.get(entity_id, [])
            ):
                continue
            if facet == "review" and entity_id not in index.review_entities:
                continue
            if facet == "conflicts" and not any(
                item["zone"] == "NO_LINK" for item in index.near_misses.get(entity_id, [])
            ):
                continue
            matched.append(entity_id)
        window = matched[offset : offset + limit]
        return {
            "status": status,
            "items": [self._card(index, entity_id) for entity_id in window],
            "total": len(matched),
            "next_offset": offset + limit if offset + limit < len(matched) else None,
        }

    def entity(self, organization_id: str, entity_id: str) -> dict[str, Any] | None:
        index = self._index(organization_id)
        if index is None or entity_id not in index.entities:
            return None
        entity = index.entities[entity_id]
        grouped: dict[str, dict[str, Any]] = {}
        for item in index.relations.get(entity_id, []):
            key = f"{item['type']}:{item['direction']}"
            group = grouped.setdefault(
                key, {"type": item["type"], "direction": item["direction"], "total": 0, "items": []}
            )
            group["total"] += 1
            if len(group["items"]) >= _LIST_LIMIT:
                continue
            other = index.entities[item["other"]]
            related = self._card(index, other.entity_id)
            if other.entity_type == "DOCUMENT_MENTION":
                related["mentions"] = [
                    self._member(index, member_id)["mention"] for member_id in other.member_ids
                ]
            elif other.entity_type in {"ORDER", "TICKET_COMPLAINT"}:
                related["golden"] = other.golden
            grouped[key]["items"].append(related)
        near = index.near_misses.get(entity_id, [])
        return {
            **self._card(index, entity_id),
            "golden": entity.golden,
            "members": [self._member(index, member_id) for member_id in entity.member_ids],
            "linking": index.linking.get(entity_id, []),
            "relations": sorted(
                grouped.values(), key=lambda item: (item["type"], item["direction"])
            ),
            "near_misses": [
                {**item, "other_card": self._card(index, item["other"])}
                for item in sorted(near, key=lambda item: (item["zone"] != "NEEDS_REVIEW",))[:20]
            ],
            "near_miss_total": len(near),
            "reviews": [
                self._review(index, item) for item in index.reviews if entity_id in item["entities"]
            ][:20],
        }

    def _review(self, index: _Index, item: dict[str, Any]) -> dict[str, Any]:
        return {
            **item,
            "sides": [
                {
                    "member": self._member(index, member_id),
                    "entity": None if entity_id is None else self._card(index, entity_id),
                }
                for member_id, entity_id in zip(item["members"], item["entities"], strict=True)
            ],
        }

    def reviews(self, organization_id: str, *, offset: int = 0, limit: int = 20) -> dict[str, Any]:
        status = self.status(organization_id)
        index = self._indexes.get(organization_id)
        if index is None:
            return {"status": status, "items": [], "total": 0, "next_offset": None}
        window = index.reviews[offset : offset + limit]
        return {
            "status": status,
            "items": [self._review(index, item) for item in window],
            "total": len(index.reviews),
            "next_offset": offset + limit if offset + limit < len(index.reviews) else None,
        }


__all__ = ["EntityExplorer", "ExplorerAsset", "ExplorerSources"]
