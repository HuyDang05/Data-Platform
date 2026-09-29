"""F009 core invariants: no run SUCCEEDED, no operational row payloads, no Layer 1 credentials."""

from __future__ import annotations

import ast
from json import dumps
from pathlib import Path

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store

_GOLD_PII = ("clean@example.com", "Clean Customer", "not-an-email")
_CREDENTIAL_IMPORTS = (
    "data_platform.layer1.infrastructure.postgres.credentials",
    "LocalCredentialResolver",
)


def _layer2_python_files() -> tuple[Path, ...]:
    return tuple(sorted(Path("src/data_platform/layer2").rglob("*.py")))


@pytest.mark.security
def test_processing_run_status_forbids_succeeded() -> None:
    assert "SUCCEEDED" not in ProcessingRunStatus.__members__
    models = Path("src/data_platform/layer2/infrastructure/db/models.py").read_text(
        encoding="utf-8"
    )
    marker = models.find('name="ck_processing_runs_status"')
    assert marker != -1
    run_check = models[max(0, marker - 500) : marker]
    assert "READY_FOR_ENTITY_RESOLUTION" in run_check
    assert "'SUCCEEDED'" not in run_check


@pytest.mark.security
def test_gold_structured_run_is_never_succeeded() -> None:
    store = queued_intake_store()
    run_id = next(iter(store.runs))
    result = process_structured(store, gold_access()).execute(TENANT, run_id)
    assert result.status == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert result.status != "SUCCEEDED"
    assert store.runs[run_id]["status"] != "SUCCEEDED"


@pytest.mark.security
def test_operational_rows_do_not_store_full_customer_payloads() -> None:
    store = queued_intake_store()
    process_structured(store, gold_access()).execute(TENANT, next(iter(store.runs)))
    dumped = dumps(
        {
            "runs": list(store.runs.values()),
            "snapshots": list(store.snapshots.values()),
            "outbox": store.outbox,
            "outbox_events": store.outbox_events,
            "quality_reports": store.quality_reports,
            "artifacts": store.artifacts,
            "extracted_batches": store.extracted_batches,
            "checkpoints": list(store.checkpoints.values()),
        },
        default=str,
    )
    for marker in _GOLD_PII:
        assert marker not in dumped
    for artifact in store.artifacts:
        assert "payload" not in artifact
        assert "rows" not in artifact


@pytest.mark.security
def test_layer2_does_not_import_layer1_credential_resolver() -> None:
    for path in _layer2_python_files():
        text = path.read_text(encoding="utf-8")
        for token in _CREDENTIAL_IMPORTS:
            assert token not in text, path
        tree = ast.parse(text, filename=path.as_posix())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert "layer1.infrastructure.postgres.credentials" not in node.module


@pytest.mark.security
def test_intake_use_case_does_not_import_controlled_access() -> None:
    source = Path(
        "src/data_platform/layer2/application/use_cases/ingest_published_asset.py"
    ).read_text(encoding="utf-8")
    assert "ControlledDataAccessPort" not in source
    assert "controlled_access" not in source
    assert IngestPublishedAsset.__module__.endswith("ingest_published_asset")
