"""Table-driven coverage for the provider-aware eligibility policy."""

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.asset_policy import (
    evaluate_asset,
)


@pytest.mark.parametrize(
    ("kind", "mime", "state", "reason"),
    [
        ("FILE", "application/pdf", "ELIGIBLE", "MIME_ALLOWED_FOR_LAYER2_HANDOFF"),
        (
            "FILE",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "ELIGIBLE",
            "MIME_ALLOWED_FOR_LAYER2_HANDOFF",
        ),
        ("FILE", "text/plain", "ELIGIBLE", "MIME_ALLOWED_FOR_LAYER2_HANDOFF"),
        ("FILE", None, "NEEDS_REVIEW", "MIME_METADATA_MISSING"),
        ("FILE", "application/x-unknown", "NEEDS_REVIEW", "MIME_TYPE_UNRECOGNIZED"),
        (
            "FILE",
            "application/vnd.google-apps.shortcut",
            "NEEDS_REVIEW",
            "SHORTCUT_REQUIRES_REVIEW",
        ),
        (
            "FILE",
            "application/vnd.google-apps.document",
            "OUT_OF_SCOPE",
            "GOOGLE_NATIVE_DOCUMENT_UNSUPPORTED_V1",
        ),
        ("FILE", "image/png", "OUT_OF_SCOPE", "IMAGE_REQUIRES_LAYER2_OCR_CONTRACT"),
        ("FILE", "text/csv", "OUT_OF_SCOPE", "STRUCTURED_OR_DUMP_DATA_OUT_OF_SCOPE"),
        (
            "FOLDER",
            "application/vnd.google-apps.folder",
            "OUT_OF_SCOPE",
            "CONTAINER_NODE_NOT_PUBLISHABLE",
        ),
    ],
)
def test_google_drive_mime_policy_v1(kind: str, mime: str | None, state: str, reason: str) -> None:
    result = evaluate_asset("google-drive", kind, {"mime_type": mime})
    assert (result.state, result.reason) == (state, reason)
    assert result.publishable_asset is (state == "ELIGIBLE")


def test_policy_never_infers_from_filename_extension() -> None:
    result = evaluate_asset(
        "google-drive", "FILE", {"name": "looks-like-a-report.pdf", "mime_type": None}
    )
    assert result.state == "NEEDS_REVIEW"


def test_mongodb_collections_are_assets_but_indexes_are_technical_nodes() -> None:
    assert evaluate_asset("mongodb", "COLLECTION", {}).state == "ELIGIBLE"
    index = evaluate_asset("mongodb", "INDEX", {})
    assert index.state == "OUT_OF_SCOPE" and not index.publishable_asset
