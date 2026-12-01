from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import CurrentIntent
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure.m01_binding import (
    to_snapshot_intent,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure.m02_step import (
    to_budget,
    to_catalog_directive,
    to_typed_reference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure.m08_context import (
    to_authorized_context,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import (
    MetadataLineageExecutionV1,
    SnapshotAuthorityRequestV1,
)

EXAMPLES = Path("specs/l4-m06-metadata-lineage-retriever/contracts/examples")


def _json(name: str) -> dict[str, object]:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def test_m08_context_and_m01_intent_preserve_server_authority() -> None:
    request = SnapshotAuthorityRequestV1.model_validate(_json("current-authority-request-v1.json"))
    context = to_authorized_context(request.authorization)
    intent = to_snapshot_intent(context.organization_id, request.intent)
    assert context.organization_id == "org-a"
    assert context.permitted_scope_keys == ("run-lineage-1",)
    assert context.filters["CLASSIFICATION"] == ("INTERNAL",)
    assert isinstance(intent, CurrentIntent)
    assert intent.organization_id == context.organization_id


def test_m02_mapping_preserves_planned_bounds_and_exact_reference() -> None:
    request = MetadataLineageExecutionV1.model_validate(_json("pdf-lineage-execution-v1.json"))
    directive = request.directive
    reference = to_typed_reference(directive.reference)  # type: ignore[union-attr]
    budget = to_budget(
        request.budget,
        max_depth=directive.max_depth,  # type: ignore[union-attr]
        max_edges=directive.max_edges,  # type: ignore[union-attr]
        limit=directive.limit,
    )
    assert reference.reference.public_id == "citation-1"
    assert reference.artifact.public_id == "artifact-pdf-1"
    assert (budget.max_depth, budget.max_edges, budget.limit) == (4, 8, 50)


def test_mapping_cannot_widen_catalog_projection_or_budget() -> None:
    with pytest.raises(ValueError):
        to_budget(
            type(
                "Budget",
                (),
                {
                    "remaining_deadline_ms": 1,
                    "port_timeout_ms": 500,
                    "max_attempts": 1,
                    "max_calls": 1,
                    "max_pages": 2,
                },
            )()
        )
    with pytest.raises(ValueError):
        to_catalog_directive(
            type(
                "Directive",
                (),
                {
                    "object_kinds": ("ASSET",),
                    "field_projection": ("raw_value",),
                    "limit": 10,
                    "cursor": None,
                },
            )()
        )
