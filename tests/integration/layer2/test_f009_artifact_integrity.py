"""Staged artifact checksums, sizes, and StructuredProcessingManifestV1 snapshot marker."""

from __future__ import annotations

from hashlib import sha256
from json import loads

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from scripts.verify_contracts import F009_MANIFEST_SCHEMA, load_json_schema

from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


@pytest.mark.integration
def test_committed_artifacts_match_object_store_checksum_and_size() -> None:
    store = queued_intake_store()
    process_structured(store, gold_access()).execute(TENANT, next(iter(store.runs)))
    kinds = {str(row["kind"]) for row in store.artifacts}
    assert "NORMALIZED_DATASET" in kinds
    assert "QUALITY_REPORT" in kinds
    assert "STRUCTURED_MANIFEST" in kinds
    for row in store.artifacts:
        payload = store.staging.read(artifact_id=row["artifact_id"])
        assert sha256(payload).hexdigest() == row["checksum_sha256"]
        assert len(payload) == int(row["size_bytes"])
        assert row["content_type"]
        if row["kind"] == "NORMALIZED_DATASET":
            lines = [line for line in payload.decode("utf-8").splitlines() if line]
            assert int(row["record_count"] or 0) == len(lines)


@pytest.mark.integration
def test_structured_manifest_records_single_snapshot_marker() -> None:
    store = queued_intake_store()
    access = gold_access()
    process_structured(store, access).execute(TENANT, next(iter(store.runs)))
    markers = {str(row["source_snapshot_marker"]) for row in store.extracted_batches}
    assert markers == {access.snapshot_marker}
    artifact = next(row for row in store.artifacts if row["kind"] == "STRUCTURED_MANIFEST")
    body = loads(store.staging.read(artifact_id=artifact["artifact_id"]).decode("utf-8"))
    Draft202012Validator(
        load_json_schema(F009_MANIFEST_SCHEMA), format_checker=FormatChecker()
    ).validate(body)
    assert body["source_snapshot_marker"] == access.snapshot_marker
    assert body["consistency_level"] == "SNAPSHOT"
    assert body["batch_count"] == 4
    assert body["dataset_disposition"] == "PASS_WITH_WARNINGS"
    assert "password" not in str(body)
    assert "clean@example.com" not in str(body)
    payload = store.staging.read(artifact_id=artifact["artifact_id"])
    assert sha256(payload).hexdigest() == artifact["checksum_sha256"]
    assert len(str(body["manifest_checksum"])) == 64
