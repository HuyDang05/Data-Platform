import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m08_quality_review.application.queries.read_layer3_manifest import (
    ReadLayer3Manifest,
)
from data_platform.layer2_processing.m08_quality_review.composition import compose_m08
from data_platform.layer2_processing.m08_quality_review.domain.artifacts import (
    ArtifactEntry,
    ArtifactGroup,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.events import (
    normalize_manifest_event_type,
)
from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    PublishedArtifactEntryV2,
    PublishedArtifactGroupV2,
    PublishedManifestCursorRequestV2,
    PublishedManifestReadRequestV2,
    PublishedManifestV2,
)

H = "a" * 64


@pytest.mark.contract
def test_published_manifest_exposes_only_accepted_entries() -> None:
    entry = PublishedArtifactEntryV2(
        logical_id="L2-M04:asset-1",
        artifact_id="batch-1",
        version=1,
        group_kind="NORMALIZED_TEXT",
        checksum=H,
        size_bytes=10,
        producer_module="L2-M04",
        accepted=True,
        retention_class="STANDARD",
    )
    manifest = PublishedManifestV2(
        manifest_id="manifest-1",
        logical_id="unit-a",
        version=1,
        organization_id="org-a",
        root_run_id="run-a",
        generation=0,
        scope_key="scope-a",
        quality_report_id="report-1",
        lineage_root=H,
        completeness="COMPLETE",
        groups=(
            PublishedArtifactGroupV2(
                kind="NORMALIZED_TEXT", required=True, applicable=True, entries=(entry,)
            ),
        ),
        content_checksum=H,
        lifecycle="PUBLISHED",
    )
    assert manifest.materializable_entries() == (entry,)
    superseded = manifest.model_copy(update={"lifecycle": "SUPERSEDED"})
    assert superseded.materializable_entries() == ()


@pytest.mark.contract
def test_unknown_manifest_version_fails_closed() -> None:
    with pytest.raises(ValidationError):
        PublishedManifestV2.model_validate({"schema_version": "999"})


class _Lookup:
    def __init__(self, manifest: ArtifactManifest | None) -> None:
        self.manifest = manifest

    def get_manifest(
        self, organization_id: str, manifest_id: str, version: int
    ) -> ArtifactManifest | None:
        del organization_id, manifest_id, version
        return self.manifest


def _domain_manifest(
    lifecycle: ManifestLifecycle = ManifestLifecycle.PUBLISHED,
) -> ArtifactManifest:
    entry = ArtifactEntry(
        "logical-1",
        "artifact-1",
        1,
        "NORMALIZED_TEXT",
        H,
        10,
        "L2-M04",
        True,
        "catalog-1",
        "STANDARD",
        ("evidence-1",),
        ("source-1",),
    )
    return ArtifactManifest(
        "manifest-1",
        "logical-manifest",
        2,
        "org-a",
        "run-a",
        0,
        "scope-a",
        (ArtifactGroup("NORMALIZED_TEXT", True, True, (entry,), "applicable"),),
        (),
        "report-1",
        H,
        "COMPLETE",
        lifecycle=lifecycle,
    )


def _request(manifest: ArtifactManifest, **updates: object) -> PublishedManifestReadRequestV2:
    values: dict[str, object] = {
        "organization_id": "org-a",
        "manifest_id": "manifest-1",
        "manifest_version": 2,
        "expected_content_checksum": manifest.content_checksum,
    }
    values.update(updates)
    return PublishedManifestReadRequestV2.model_validate(values)


@pytest.mark.contract
def test_reader_projects_exact_manifest_and_keeps_superseded_for_audit() -> None:
    manifest = _domain_manifest(ManifestLifecycle.SUPERSEDED)
    projected = ReadLayer3Manifest(_Lookup(manifest)).read(_request(manifest))
    assert projected.lifecycle == "SUPERSEDED"
    assert projected.quality_report_id == "report-1"
    assert projected.lineage_root == H
    assert projected.completeness == "COMPLETE"
    assert projected.groups[0].entries[0].checksum == H
    assert projected.materializable_entries() == ()


@pytest.mark.contract
@pytest.mark.parametrize(
    ("updates", "code"),
    [
        ({"organization_id": "org-b"}, "L2-M08-ORGANIZATION-MISMATCH"),
        ({"manifest_version": 1}, "L2-M08-MANIFEST-VERSION-MISMATCH"),
        ({"expected_content_checksum": "b" * 64}, "L2-M08-MANIFEST-CHECKSUM-MISMATCH"),
    ],
)
def test_reader_fails_closed_on_tenant_version_or_checksum(
    updates: dict[str, object], code: str
) -> None:
    manifest = _domain_manifest()
    with pytest.raises(ValueError, match=code):
        ReadLayer3Manifest(_Lookup(manifest)).read(_request(manifest, **updates))


@pytest.mark.contract
def test_revoked_manifest_is_auditable_but_never_materializable() -> None:
    manifest = _domain_manifest(ManifestLifecycle.REVOKED)
    projected = ReadLayer3Manifest(_Lookup(manifest)).read(_request(manifest))
    assert projected.lifecycle == "REVOKED"
    assert projected.materializable_entries() == ()


@pytest.mark.contract
def test_reader_is_wired_to_the_existing_m08_unit_of_work() -> None:
    composition = compose_m08()
    manifest = _domain_manifest()
    with composition.uow_factory() as uow:
        uow.publication.save_manifest(manifest)
        uow.commit()
    projected = composition.manifest_reader.read(_request(manifest))
    assert projected.manifest_id == manifest.manifest_id


@pytest.mark.contract
def test_cursor_request_is_tenant_bound_and_bounded() -> None:
    request = PublishedManifestCursorRequestV2(organization_id="org-a", page_size=500)
    assert request.consumer_module == "L3-M04"
    with pytest.raises(ValidationError):
        PublishedManifestCursorRequestV2(organization_id="org-a", page_size=501)


@pytest.mark.contract
def test_legacy_manifest_event_normalizes_to_canonical_name() -> None:
    assert normalize_manifest_event_type("layer2.m08.manifest.published.v1") == (
        "layer2.artifact-manifest.published.v1"
    )
