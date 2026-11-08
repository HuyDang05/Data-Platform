from data_platform.layer2.quality_review.domain.artifacts import ArtifactGroup, Omission
from data_platform.layer2.quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2.quality_review.domain.partial import validate_partial


def compose(
    *,
    manifest_id: str,
    logical_id: str,
    version: int,
    organization_id: str,
    run_id: str,
    generation: int,
    scope_key: str,
    groups: tuple[ArtifactGroup, ...],
    omissions: tuple[Omission, ...],
    quality_report_id: str,
    lineage_root: str,
    allow_partial: bool,
    workflow_snapshot_id: str,
    input_root: str,
    policy_root: str,
) -> ArtifactManifest:
    completeness = validate_partial(groups, omissions, allow_partial)
    return ArtifactManifest(
        manifest_id,
        logical_id,
        version,
        organization_id,
        run_id,
        generation,
        scope_key,
        groups,
        omissions,
        quality_report_id,
        lineage_root,
        completeness,
        workflow_snapshot_id,
        input_root,
        policy_root,
    )


__all__ = ["compose"]
