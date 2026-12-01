"""M06 accepted-only public reader adapter."""

from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    SemanticArtifactReadResponseV1,
    SemanticBatchPageV1,
)


def accepted_references(page: SemanticBatchPageV1) -> dict[str, str]:
    if page.view != "ACCEPTED_ONLY":
        raise ValueError("L3-M03 requires an accepted-only semantic page")
    return {item.artifact_id: item.checksum for item in page.items}


def validate_exact_artifact(
    page: SemanticBatchPageV1, response: SemanticArtifactReadResponseV1
) -> None:
    accepted = accepted_references(page)
    reference = response.reference
    if accepted.get(reference.artifact_id) != reference.checksum:
        raise ValueError("semantic artifact did not originate from this accepted-only page")
    if reference.disposition != "ACCEPTED" or response.artifact.disposition.state != "ACCEPTED":
        raise ValueError("semantic artifact is not accepted")


__all__ = ["accepted_references", "validate_exact_artifact"]
