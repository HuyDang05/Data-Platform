"""Verify M08 public publication authority before applying final completion to M01."""

from typing import Protocol

from data_platform.layer2.processing_workflow.application.commands.apply_m08_status_v2 import (
    M08RunProjection,
    apply_completion,
)
from data_platform.layer2.processing_workflow.public.v2.review import M08FinalCompletionV2
from data_platform.layer2.quality_review.public.v1 import PublishedManifestBindingV1


class PublishedManifestAuthority(Protocol):
    def read_published_binding(
        self, organization_id: str, manifest_id: str
    ) -> PublishedManifestBindingV1 | None: ...


def consume_completion(
    current: M08RunProjection,
    organization_id: str,
    completion: M08FinalCompletionV2,
    authority: PublishedManifestAuthority,
) -> M08RunProjection:
    binding = authority.read_published_binding(
        organization_id, completion.manifest_ref.id
    )
    if binding is None:
        raise ValueError("L2-PUBLICATION-NOT-AUTHORITATIVE")
    if (
        str(binding.root_run_id) != current.run_id
        or binding.generation != completion.generation
        or binding.manifest_ref != completion.manifest_ref
        or binding.manifest_ref.checksum != completion.manifest_checksum
        or binding.publication_key != completion.publication_receipt_ref.id
        or binding.receipt_set_root != completion.publication_receipt_ref.checksum
        or (completion.outcome == "PARTIAL") != (binding.completeness == "PARTIAL")
    ):
        raise ValueError("L2-PUBLICATION-COMPLETION-BINDING-MISMATCH")
    return apply_completion(current, completion)


__all__ = ["PublishedManifestAuthority", "consume_completion"]
