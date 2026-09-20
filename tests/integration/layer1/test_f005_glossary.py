"""RULE_GLOSSARY degraded path and last-known-good snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.glossary_snapshot import GlossarySnapshotRecord
from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    default_component_versions,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _Repo,
    _running,
    _Source,
    _Unit,
    _version,
)


class _UnavailableGlossary:
    def load(self) -> GlossarySnapshotRecord:
        raise OSError("glossary snapshot missing")


@pytest.mark.integration
def test_glossary_unavailable_keeps_rules_and_marks_degraded() -> None:
    asset_id = uuid4()
    version = _version(asset_id, ("email", "phone"))
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_GLOSSARY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-glossary-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="e" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        _UnavailableGlossary(),
    ).execute(run, message)
    stored = unit.classifications[classification.id]
    assert outcome.status == "succeeded"
    assert stored.degraded_execution is True
    assert stored.effective_mode is ClassificationMode.RULE_ONLY
    assert stored.error_code == "GLOSSARY_UNAVAILABLE"
    assert unit.signals
    assert all(item.get("term_id") is None for item in unit.claims)
    assert all(item["method"] != "LLM" for item in unit.claims)


@pytest.mark.integration
def test_file_snapshot_returns_last_known_good_after_read_failure(tmp_path: Path) -> None:
    source = Path("infra/fixtures/classification/glossary-f005-v1.json")
    copy = tmp_path / "glossary.json"
    copy.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    snapshot = FileGlossarySnapshot(copy)
    first = snapshot.load()
    copy.write_text("{", encoding="utf-8")
    second = snapshot.load()
    assert first.snapshot_version == "glossary-f005-v1"
    assert second.snapshot_version == first.snapshot_version
    assert {term.term_id for term in second.terms} == {term.term_id for term in first.terms}
    copy.write_text(json.dumps({"snapshot_version": "broken", "terms": "nope"}), encoding="utf-8")
    third = snapshot.load()
    assert third.snapshot_version == first.snapshot_version
