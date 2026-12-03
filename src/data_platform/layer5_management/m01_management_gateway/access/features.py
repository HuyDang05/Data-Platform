"""Feature catalog of the Control Plane and the gateway routes each feature guards.

A *feature* is either a screen (``screen.<nav key>``, the sidebar item of the web app) or a command
(``action.<key>``, the same keys as ``COMMAND_ROLES`` in the web app). The platform administrator
grants features per role; ``PLATFORM_ADMIN`` / ``ADMINISTRATOR`` always hold every feature and are
not editable. Defaults reproduce the role checks the gateway had before accounts existed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

ADMIN_ROLES = frozenset({"PLATFORM_ADMIN", "ADMINISTRATOR"})
EDITABLE_ROLES: tuple[str, ...] = ("OPERATOR", "DATA_STEWARD", "APPROVER", "REVIEWER", "AUDITOR")
ACCOUNT_ROLES: tuple[str, ...] = ("PLATFORM_ADMIN", *EDITABLE_ROLES)

FeatureKind = Literal["screen", "action"]

_ALL = EDITABLE_ROLES
_OP = ("OPERATOR",)


@dataclass(frozen=True, slots=True)
class Feature:
    key: str
    kind: FeatureKind
    group: str
    label: str
    description: str
    default_roles: tuple[str, ...]


def _screen(key: str, group: str, label: str, roles: tuple[str, ...], description: str) -> Feature:
    return Feature(f"screen.{key}", "screen", group, label, description, roles)


def _action(key: str, group: str, label: str, roles: tuple[str, ...], description: str) -> Feature:
    return Feature(f"action.{key}", "action", group, label, description, roles)


FEATURES: tuple[Feature, ...] = (
    # Screens (Overview and Settings are always available).
    _screen("sources", "Sources", "Sources", _ALL, "Source list and source details"),
    _screen(
        "connectors",
        "Sources",
        "Connectors",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Connector catalog",
    ),
    _screen("assets", "Sources", "Asset Explorer", _ALL, "Discovered assets"),
    _screen(
        "publish",
        "Sources",
        "Approvals & Publishing",
        ("OPERATOR", "DATA_STEWARD", "APPROVER", "AUDITOR"),
        "Publish candidates",
    ),
    _screen(
        "validation",
        "Sources",
        "Validation & Discovery",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Layer 1 validation and discovery runs",
    ),
    _screen(
        "pipeline",
        "Processing",
        "Processing Overview",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Layer 2 pipeline overview",
    ),
    _screen(
        "runs",
        "Processing",
        "Processing Runs",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Processing runs and run details",
    ),
    _screen("stages", "Processing", "Stage Orchestration", ("OPERATOR",), "Start M05-M08 stages"),
    _screen(
        "entities",
        "Outputs",
        "Entities",
        ("OPERATOR", "DATA_STEWARD", "REVIEWER", "AUDITOR"),
        "Resolved entities and 360° profiles",
    ),
    _screen(
        "semantic",
        "Outputs",
        "Semantics",
        ("OPERATOR", "DATA_STEWARD", "REVIEWER", "AUDITOR"),
        "Semantic enrichment results",
    ),
    _screen(
        "chunks",
        "Outputs",
        "Chunks & Search",
        ("OPERATOR", "DATA_STEWARD", "REVIEWER"),
        "Chunks and search preview",
    ),
    _screen("quality", "Quality", "Quality Dashboard", _ALL, "Quality reports"),
    _screen(
        "review",
        "Quality",
        "Review Workspace",
        ("OPERATOR", "DATA_STEWARD", "REVIEWER"),
        "Entity resolution and quality review queues",
    ),
    _screen("catalog", "Catalog & Query", "Data Catalog", _ALL, "Published manifests"),
    _screen(
        "lineage",
        "Catalog & Query",
        "Lineage",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Layer 3 lineage graph",
    ),
    _screen(
        "sync",
        "Catalog & Query",
        "Knowledge Store Sync",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Layer 3 synchronisation status",
    ),
    _screen(
        "query",
        "Catalog & Query",
        "Knowledge Query",
        ("OPERATOR", "DATA_STEWARD", "REVIEWER", "AUDITOR"),
        "Governed knowledge questions",
    ),
    _screen("health", "Monitoring", "System Health", ("OPERATOR", "AUDITOR"), "Component health"),
    _screen(
        "alerts", "Monitoring", "Alerts & Errors", ("OPERATOR", "AUDITOR"), "Failures and alerts"
    ),
    _screen(
        "policy",
        "Administration",
        "Policies",
        ("OPERATOR", "DATA_STEWARD", "AUDITOR"),
        "Normalization, resolution and access policies",
    ),
    _screen("audit", "Administration", "Audit Log", ("AUDITOR",), "Audit events of every layer"),
    # Commands.
    _action("sourceCreate", "Sources", "Create source", _OP, "Register a new source"),
    _action(
        "sourceRun",
        "Sources",
        "Validate / discover source",
        _OP,
        "Run validation and discovery, cancel or retry Layer 1 runs",
    ),
    _action(
        "candidateDecision",
        "Sources",
        "Review and publish assets",
        ("APPROVER", "DATA_STEWARD"),
        "Approve, reject or publish candidate assets",
    ),
    _action(
        "runControl",
        "Processing",
        "Control processing runs",
        _OP,
        "Process manifests; retry, restart, cancel or delete runs",
    ),
    _action("stageStart", "Processing", "Start stages", _OP, "Start M05, M06, M07 and M08 stages"),
    _action(
        "m05ReviewDecision",
        "Quality",
        "Decide entity resolution reviews",
        ("OPERATOR", "REVIEWER"),
        "Accept or reject entity matches",
    ),
    _action(
        "m08ReviewDecision",
        "Quality",
        "Decide quality reviews",
        ("REVIEWER", "DATA_STEWARD"),
        "Approve or reject results held by the quality gate",
    ),
    _action(
        "m08ReviewReconcile",
        "Quality",
        "Reconcile quality reviews",
        ("REVIEWER", "DATA_STEWARD", "OPERATOR"),
        "Retry a failed review effect",
    ),
    _action(
        "layer3Resync",
        "Catalog & Query",
        "Resync knowledge store",
        _OP,
        "Verify, repair or rebuild a Layer 3 manifest",
    ),
    _action(
        "knowledgeQuery",
        "Catalog & Query",
        "Ask knowledge questions",
        ("OPERATOR", "AUDITOR", "DATA_STEWARD", "REVIEWER"),
        "Send questions to Layer 4",
    ),
)

FEATURE_KEYS = frozenset(feature.key for feature in FEATURES)


def default_role_features() -> dict[str, list[str]]:
    return {
        role: [feature.key for feature in FEATURES if role in feature.default_roles]
        for role in EDITABLE_ROLES
    }


@dataclass(frozen=True, slots=True)
class RouteRule:
    method: str
    pattern: re.Pattern[str]
    feature: str


_ID = r"[^/]+"


def _rule(method: str, path: str, feature: str) -> RouteRule:
    return RouteRule(method, re.compile(f"^{path}$"), feature)


# Paths are relative to /api/management/v1. Reads shared by several screens are not listed:
# hiding a screen must not break the others that read the same projection.
ROUTE_RULES: tuple[RouteRule, ...] = (
    _rule("POST", "/sources", "action.sourceCreate"),
    _rule("POST", f"/sources/{_ID}/actions/{_ID}", "action.sourceRun"),
    _rule("POST", f"/runs/{_ID}/actions/(cancel|retry)", "action.sourceRun"),
    _rule("POST", f"/candidates/{_ID}/assets/{_ID}/review", "action.candidateDecision"),
    _rule("POST", f"/candidates/{_ID}/actions/{_ID}", "action.candidateDecision"),
    _rule("POST", f"/layer2/runs/{_ID}/actions/{_ID}", "action.runControl"),
    _rule("DELETE", f"/layer2/runs/{_ID}", "action.runControl"),
    _rule("POST", f"/layer2/manifests/{_ID}/actions/process", "action.runControl"),
    _rule(
        "POST",
        "/layer2/(entity-resolution|semantic-enrichment|chunking-embedding|quality-review)"
        "/actions/(start|build-index)",
        "action.stageStart",
    ),
    _rule("POST", f"/layer2/entity-resolution/reviews/{_ID}/decision", "action.m05ReviewDecision"),
    _rule(
        "POST", f"/layer2/quality-review/review-items/{_ID}/decision", "action.m08ReviewDecision"
    ),
    _rule(
        "POST", f"/layer2/quality-review/review-items/{_ID}/reconcile", "action.m08ReviewReconcile"
    ),
    _rule("POST", "/layer3/resync", "action.layer3Resync"),
    _rule("POST", "/knowledge/query", "action.knowledgeQuery"),
    _rule("GET", "/audit", "screen.audit"),
    _rule("GET", "/governance/access-policies", "screen.policy"),
    _rule("POST", "/layer3/lineage", "screen.lineage"),
)


def feature_for(method: str, relative_path: str) -> str | None:
    path = relative_path.rstrip("/") or "/"
    for rule in ROUTE_RULES:
        if rule.method == method.upper() and rule.pattern.match(path):
            return rule.feature
    return None


__all__ = [
    "ACCOUNT_ROLES",
    "ADMIN_ROLES",
    "EDITABLE_ROLES",
    "FEATURES",
    "FEATURE_KEYS",
    "ROUTE_RULES",
    "Feature",
    "default_role_features",
    "feature_for",
]
