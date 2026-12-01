"""L5-M07 audit explorer: one newest-first event list across the layers that record audit.

Sources (each optional; a missing one is reported in ``sources``, never faked):

* ``L1``: Layer 1 audit tables (L1-M01 source registry, L1-M03 runs/candidates), paged in SQL.
* ``L2``: recorded human review decisions (L2-M05 entity pairs, L2-M08 semantic results).
* ``L4``: Layer 4 knowledge-access audit projections kept in a bounded in-process ring.

Layer 3 does not expose an audit read to Layer 5. Events carry identifiers, action, outcome
and the reviewed reason only, never business payloads.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayService,
    GatewayUnavailable,
)

LAYERS = frozenset({"L1", "L2", "L4"})


class Layer4AuditReader(Protocol):
    def recent(self, organization_id: str, limit: int = 200) -> list[dict[str, Any]]: ...


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _position(cursor: str | None) -> tuple[datetime, str] | None:
    if not cursor:
        return None
    occurred, separator, identity = cursor.rpartition("|")
    try:
        if not separator:
            raise ValueError("separator")
        return _aware(datetime.fromisoformat(occurred)), identity
    except ValueError as error:
        raise GatewayUnavailable(
            "MANAGEMENT_CURSOR_INVALID", "invalid audit cursor", 422
        ) from error


def _key(item: dict[str, Any]) -> tuple[datetime, str]:
    return _aware(datetime.fromisoformat(str(item["timestamp"]))), str(item["audit_id"])


class AuditExplorerFacade:
    def __init__(
        self,
        gateway: GatewayService | None,
        *,
        layer2_events: Callable[[str], dict[str, Any]] | None = None,
        layer4_audit: Layer4AuditReader | None = None,
    ) -> None:
        self._gateway = gateway
        self._layer2_events = layer2_events
        self._layer4_audit = layer4_audit
        self._l1_error: GatewayUnavailable | None = None

    def events(
        self,
        organization_id: str,
        *,
        correlation_id: str | None = None,
        layers: frozenset[str] = LAYERS,
        resource: str | None = None,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        position = _position(cursor)
        since = None if since is None else _aware(since)
        sources: dict[str, str] = {"L3": "NOT_EXPOSED"}
        items: list[dict[str, Any]] = []
        if "L1" in layers:
            items.extend(
                self._layer1(
                    organization_id, sources, correlation_id, resource, since, position, limit
                )
            )
        if "L2" in layers:
            items.extend(self._layer2(organization_id, sources))
        if "L4" in layers:
            items.extend(self._layer4(organization_id, sources))
        live = {"CONNECTED", "PARTIAL", "IN_PROCESS_RING"}
        if not any(state in live for state in sources.values()):
            # Nothing that records audit is composed: fail closed, never an empty "all clear".
            raise self._l1_error or GatewayUnavailable(
                "MANAGEMENT_DEPENDENCY_UNAVAILABLE",
                "audit is not composed for the current runtime profile",
            )
        selected = [
            item
            for item in items
            if (correlation_id is None or item.get("correlation_id") == correlation_id)
            and (resource is None or item.get("resource") == resource)
            and (since is None or _key(item)[0] >= since)
            and (position is None or _key(item) < position)
        ]
        selected.sort(key=_key, reverse=True)
        page = selected[:limit]
        next_cursor = (
            f"{page[-1]['timestamp']}|{page[-1]['audit_id']}"
            if len(selected) > limit and page
            else None
        )
        return {"items": page, "next_cursor": next_cursor, "sources": sources}

    def _layer1(
        self,
        organization_id: str,
        sources: dict[str, str],
        correlation_id: str | None,
        resource: str | None,
        since: datetime | None,
        position: tuple[datetime, str] | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        if self._gateway is None:
            sources["L1"] = "NOT_CONFIGURED"
            return []
        try:
            items = self._gateway.audit_events(
                organization_id,
                correlation_id=correlation_id,
                source_id=resource,
                since=since,
                # L1 keysets on (occurred_at, uuid); a non-L1 id only bounds the time.
                cursor=None
                if position is None
                else f"{position[0].isoformat()}|{_layer1_identity(position[1])}",
                limit=limit,
            )
        except GatewayUnavailable as error:
            self._l1_error = error
            sources["L1"] = "UNAVAILABLE"
            return []
        sources["L1"] = "CONNECTED"
        return items

    def _layer2(self, organization_id: str, sources: dict[str, str]) -> list[dict[str, Any]]:
        if self._layer2_events is None:
            sources["L2"] = "NOT_CONFIGURED"
            return []
        try:
            found = self._layer2_events(organization_id)
        except Exception:
            sources["L2"] = "UNAVAILABLE"
            return []
        m05, m08 = found.get("m05"), found.get("m08")
        sources["L2"] = (
            "CONNECTED"
            if m05 is not None and m08 is not None
            else "PARTIAL"
            if m05 is not None or m08 is not None
            else "NOT_CONFIGURED"
        )
        events: list[dict[str, Any]] = []
        for item in m05 or []:
            events.append(
                {
                    "audit_id": f"m05:{item.get('candidate_id')}",
                    "layer": "L2",
                    "module": "L2-M05",
                    "actor": item.get("actor_id"),
                    "action": "REVIEW_DECISION",
                    "resource": item.get("review_requirement_id"),
                    "resource_kind": "M05_REVIEW_REQUIREMENT",
                    "timestamp": item.get("decided_at"),
                    "correlation_id": None,
                    "request_id": None,
                    "outcome": item.get("action"),
                    "reason": item.get("note"),
                    "metadata": {
                        "candidate_id": item.get("candidate_id"),
                        "candidate_kind": item.get("candidate_kind"),
                        "relation_id": item.get("relation_id"),
                    },
                }
            )
        for item in m08 or []:
            events.append(
                {
                    "audit_id": f"m08:{item.get('decision_id') or item.get('requirement_id')}",
                    "layer": "L2",
                    "module": "L2-M08",
                    "actor": item.get("actor_id"),
                    "action": "REVIEW_DECISION",
                    "resource": item.get("artifact_id"),
                    "resource_kind": "M06_SEMANTIC_RESULT",
                    "timestamp": item.get("decided_at"),
                    "correlation_id": None,
                    "request_id": None,
                    "outcome": item.get("action"),
                    "reason": item.get("reason"),
                    "metadata": {
                        "requirement_id": item.get("requirement_id"),
                        "asset_id": item.get("asset_id"),
                        "semantic_key": item.get("semantic_key"),
                        "effect_state": item.get("effect_state"),
                        "receipt_state": item.get("receipt_state"),
                    },
                }
            )
        return [item for item in events if item["timestamp"]]

    def _layer4(self, organization_id: str, sources: dict[str, str]) -> list[dict[str, Any]]:
        if self._layer4_audit is None:
            sources["L4"] = "NOT_CONFIGURED"
            return []
        sources["L4"] = "IN_PROCESS_RING"
        events: list[dict[str, Any]] = []
        for item in self._layer4_audit.recent(organization_id, limit=500):
            refs = item.get("snapshot_refs") or []
            events.append(
                {
                    "audit_id": f"l4:{item.get('event_id')}",
                    "layer": "L4",
                    "module": "L4-M01",
                    "actor": item.get("principal_id"),
                    "action": "KNOWLEDGE_QUERY",
                    "resource": refs[0].get("scope_key")
                    if refs and isinstance(refs[0], dict)
                    else None,
                    "resource_kind": "SCOPE" if refs else None,
                    "timestamp": item.get("occurred_at"),
                    "correlation_id": item.get("correlation_id"),
                    "request_id": item.get("request_id"),
                    "outcome": item.get("outcome"),
                    "reason": item.get("denial_reason_code"),
                    "metadata": {
                        "purpose": item.get("purpose"),
                        "modalities": item.get("modalities"),
                        "mask_count": item.get("mask_count"),
                        "duration_ms": item.get("duration_ms"),
                        "policy_decision_id": item.get("policy_decision_id"),
                        "policy_checksum": item.get("policy_checksum"),
                        "snapshot_refs": refs,
                    },
                }
            )
        return [item for item in events if item["timestamp"]]


def _layer1_identity(identity: str) -> str:
    """Keep an L1 uuid; any other id bounds by time only (all ids at that instant pass)."""
    try:
        return str(UUID(identity))
    except ValueError:
        return "ffffffff-ffff-ffff-ffff-ffffffffffff"


__all__ = ["LAYERS", "AuditExplorerFacade", "Layer4AuditReader"]
