from collections.abc import Callable

import pytest

from data_platform.layer4_access.m02_retrieval_planner.public.v1 import PlanningRequestV1

SHA = "a" * 64
SHA_B = "b" * 64


@pytest.fixture
def request_factory() -> Callable[..., PlanningRequestV1]:
    def make(
        *,
        query_kind: str = "EXACT_ENTITY",
        requested_mode: str = "STRUCTURED",
        evidence_requirement: str = "FACT_ONLY",
        anchor_kind: str | None = "ORDER",
        entity_types: tuple[str, ...] = (),
        scopes: tuple[str, ...] = ("sales",),
        selector_mode: str = "CURRENT",
        capabilities: tuple[str, ...] = ("CURATED",),
        capability_state: str = "AVAILABLE",
        client_sources: tuple[str, ...] = (),
        authorized_sources: tuple[str, ...] = (),
        deadline_ms: int = 1000,
    ) -> PlanningRequestV1:
        anchor = None
        if anchor_kind:
            anchor = {
                "anchor_kind": anchor_kind,
                "stable_id": "entity-001",
                "verification": "INPUT_VERIFIED",
                "scope_key": scopes[0],
            }
        query = {
            "query_kind": query_kind,
            "requested_mode": requested_mode,
            "evidence_requirement": evidence_requirement,
            "anchor": anchor,
            "entity_types": entity_types,
            "query_checksum": SHA if query_kind == "RELEVANT_TEXT" else None,
            "client_filters": {"source_ids": client_sources},
        }
        profiles = []
        for scope in scopes:
            for modality in capabilities:
                profile = {
                    "scope_key": scope,
                    "modality": modality,
                    "state": capability_state,
                    "producer": {
                        "id": f"producer-{modality.lower()}",
                        "version": 1,
                        "checksum": SHA,
                    },
                    "supported_filter_dimensions": ["SCOPE", "SOURCE"],
                    "selector_modes": [selector_mode],
                }
                if modality == "LEXICAL":
                    profile.update(profile_root=SHA, vocabulary_root=SHA_B)
                if modality == "DENSE":
                    profile.update(profile_root=SHA, model_id="embed-1", model_revision="r1")
                profiles.append(profile)
        return PlanningRequestV1.model_validate(
            {
                "request_id": "req-1",
                "correlation_id": "corr-1",
                "organization_id": "org-1",
                "query": query,
                "authorization": {
                    "principal_id": "principal-1",
                    "organization_id": "org-1",
                    "purpose_code": "analytics",
                    "policy": {"id": "policy", "version": 1, "checksum": SHA},
                    "permitted_scope_keys": list(scopes),
                    "filters": {"scope_keys": list(scopes), "source_ids": authorized_sources},
                },
                "snapshot_bindings": [
                    {
                        "binding_ref": f"binding-{scope}",
                        "organization_id": "org-1",
                        "scope_key": scope,
                        "selector_mode": selector_mode,
                        "manifest_id": f"manifest-{scope}",
                        "manifest_version": 1,
                        "manifest_checksum": SHA,
                        "receipt_id": f"receipt-{scope}",
                        "receipt_checksum": SHA_B,
                        "head_token": "accepted-head" if selector_mode == "CURRENT" else None,
                    }
                    for scope in scopes
                ],
                "capabilities": profiles,
                "budget": {
                    "remaining_deadline_ms": deadline_ms,
                    "max_scopes": 4,
                    "max_steps": 16,
                    "max_dependencies_per_step": 4,
                    "max_concurrency": 4,
                    "top_k": 20,
                    "page_size": 100,
                    "max_hops": 3,
                    "max_nodes": 100,
                    "lineage_limit": 100,
                    "lineage_max_edges": 12,
                    "predecessor_fan_out": 20,
                },
                "rule_set": {"id": "closed-rules", "version": 1, "checksum": SHA},
            }
        )

    return make
