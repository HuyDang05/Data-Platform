import pytest

from data_platform.layer3_storage.m04_metadata_lineage.domain.lineage import (
    LineageEdge,
    trace_completeness,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.references import (
    AvailableValue,
    SourceReference,
)

H = "a" * 64


def test_drive_and_mongo_fields_are_explicit() -> None:
    drive = SourceReference.drive(
        "org-a",
        "source-1",
        "asset-1",
        "file-1",
        AvailableValue.not_provided(),
        AvailableValue.not_provided(),
        AvailableValue.not_provided(),
    )
    assert drive.collection.availability == "NOT_APPLICABLE"
    mongo = SourceReference.mongo("org-a", "source-2", "asset-2", "records", "abc")
    assert mongo.file_id.availability == "NOT_APPLICABLE"


def test_required_broken_edge_reports_missing_and_cross_tenant_fails() -> None:
    broken = LineageEdge(
        "org-a",
        "edge-1",
        "catalog:a",
        "source:b",
        "SOURCED_FROM",
        H,
        True,
        "BROKEN",
        "SOURCE_NOT_FOUND",
    )
    assert trace_completeness((broken,)) == ("MISSING", ("SOURCE_NOT_FOUND",))
    with pytest.raises(ValueError, match="LINEAGE_TENANT_MISMATCH"):
        LineageEdge("org-a", "edge-2", "org-a:a", "org-b:b", "SOURCED_FROM", H, True, "VERIFIED")
