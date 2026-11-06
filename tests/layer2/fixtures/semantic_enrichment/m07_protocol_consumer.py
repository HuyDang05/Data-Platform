"""Minimal M07 consumer proving accepted-only enforcement at the public boundary."""

from data_platform.layer2.semantic_enrichment.public.v1 import SemanticBatchPageV1


def semantic_text_inputs(page: SemanticBatchPageV1) -> tuple[str, ...]:
    if page.view != "ACCEPTED_ONLY":
        raise ValueError("M07 consumes only ACCEPTED_ONLY semantic pages")
    if any(item.disposition != "ACCEPTED" for item in page.items):
        raise ValueError("non-accepted semantic artifact reached M07")
    return tuple(item.artifact_id for item in page.items)


__all__ = ["semantic_text_inputs"]
