"""Capability-gated L4-M06 boundary adapters."""

from .l3_catalog import L3CatalogAdapter
from .l3_head import L3HeadAdapter
from .l3_lineage import L3LineageAdapter
from .m01_binding import to_snapshot_intent
from .m02_step import to_budget, to_catalog_directive, to_typed_reference
from .m08_context import to_authorized_context

__all__ = [
    "L3CatalogAdapter",
    "L3HeadAdapter",
    "L3LineageAdapter",
    "to_authorized_context",
    "to_budget",
    "to_catalog_directive",
    "to_snapshot_intent",
    "to_typed_reference",
]
