"""Resolve a reference for the exact Layer 2 workload audience."""

from __future__ import annotations

from datetime import datetime

from ...domain.references import ReadReference
from ..authorization import authorize
from ..models import AccessContext


def resolve_reference(
    reference: ReadReference,
    *,
    context: AccessContext,
    organization_id: str,
    requested_capabilities: set[str],
    now: datetime,
) -> ReadReference:
    authorize(
        context,
        action="resolve-reference",
        resource_organization_id=organization_id,
        audience="layer2-ingestion",
    )
    return reference.resolve(now=now, requested=requested_capabilities)
