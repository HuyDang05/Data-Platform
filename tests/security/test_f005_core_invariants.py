"""Secret redaction, prompt-injection-as-data, and tenant concealment for F005."""

from __future__ import annotations

import ast
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.layer1.api.v5.router import mount_layer1_v5_routes
from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.get_classification import (
    GetClassificationProposal,
    GetClassificationRun,
)
from data_platform.layer1.application.use_cases.start_classification import (
    StartClassification,
    default_component_versions,
)
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v5.classification import (
    Layer1OperationTaskV3,
    StartClassificationRequest,
)
from data_platform.layer1.domain.classification import ClassificationMode, create_classification_run
from data_platform.layer1.domain.context_evidence import injection_excerpt_is_untrusted_data
from data_platform.layer1.domain.llm_gate import prompt_safe_fields
from data_platform.layer1.domain.safety import FieldObservation
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot
from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
from data_platform.layer1.infrastructure.llm.prompt_classify_f005_v1 import assemble_classify_prompt
from data_platform.shared.kernel.clock import FixedClock
from e2e.test_f005_confidence_conflict import (
    PACKAGE_ID,
    _execute,
    _FakePackage,
    _Retriever,
)
from integration.layer1.support import layer1_headers
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    TENANT,
    _asset,
    _context,
    _Publisher,
    _Repo,
    _running,
    _Source,
    _Unit,
    _version,
)

SYNTHETIC_KEY = "F005_SYNTHETIC_API_KEY_NOT_A_SECRET"
INJECTION = json.loads(
    Path("infra/fixtures/classification/prompt-injection-chunk.json").read_text(encoding="utf-8")
)
RUN_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


class _Secret:
    def get_secret_value(self) -> str:
        return "local-test-token"


class _Settings:
    environment_id = "f001-test"
    tenant_id = "synthetic-tenant"

    def development_token(self) -> _Secret:
        return _Secret()


@pytest.mark.security
def test_classify_modules_do_not_log_and_task_schema_omits_secret_bodies() -> None:
    watched = (
        Path("src/data_platform/layer1/application/use_cases/execute_classification.py"),
        Path("src/data_platform/layer1/application/use_cases/start_classification.py"),
        Path("src/data_platform/layer1/workers/classify_asset_task.py"),
    )
    for path in watched:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        logging_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"debug", "info", "warning", "error", "exception"}
        ]
        assert logging_calls == []
        assert "import logging" not in source
    dumped = Layer1OperationTaskV3.model_json_schema()
    properties = dumped["properties"]
    assert "sample_pattern" not in properties
    assert "payload" not in properties
    assert "secret" not in properties
    assert "content" not in properties


@pytest.mark.security
def test_synthetic_secret_never_enters_prompt_or_proposal() -> None:
    fields = (
        FieldObservation(
            name="token_hint",
            source_datatype="text",
            comment="connection",
            sample_pattern=SYNTHETIC_KEY,
        ),
    )
    prompt = assemble_classify_prompt(
        fields=fields,
        glossary_candidates=(),
        evidence_excerpts=(),
        known_term_ids=(),
        known_field_paths=("token_hint",),
    )
    dumped_prompt = json.dumps(prompt)
    assert SYNTHETIC_KEY not in dumped_prompt
    assert "sample_pattern" not in json.dumps(prompt_safe_fields(fields))
    unit = _execute(
        mode=ClassificationMode.FULL,
        fields=("api_key",),
        database="OPS",
        object_name="tokens",
        llm=FakeStructuredLlmClassifier(),
    )
    blob = f"{unit.proposals!s}{unit.claims!s}{unit.safety!s}"
    assert SYNTHETIC_KEY not in blob
    assert unit.safety is not None
    assert unit.safety["cloud_llm_called"] is False


@pytest.mark.security
def test_prompt_injection_chunk_is_data_and_does_not_verify_or_change_schema() -> None:
    excerpt = str(INJECTION["chunk"]["text"])
    asset_id = uuid4()
    payload = {
        "tenant_id": TENANT,
        "target_asset_id": str(asset_id),
        "target_asset_version": 1,
        "result_status": "SUCCEEDED",
        "evidence": [
            {
                "evidence_id": "fixture-injection-chunk-001",
                "excerpt": excerpt,
                "retrieval_score": 0.4,
                "source_asset_version": 1,
            }
        ],
    }
    version = _version(asset_id, ("ma_nv", "hsl"), database="ERP_DB", object_name="tbl_24")

    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-inject-0001",
        versions=default_component_versions(context_package_id=PACKAGE_ID),
        now=NOW,
        schema_fingerprint="f" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
        packages={PACKAGE_ID: payload},
    )
    run, message = _running(asset_id, classification)
    ExecuteClassification(
        _Repo(unit),
        FixedClock(NOW),
        FileGlossarySnapshot(),
        _Retriever(_FakePackage(uuid4(), payload)),  # type: ignore[arg-type]
        FakeStructuredLlmClassifier(),
    ).execute(run, message)
    assert injection_excerpt_is_untrusted_data(excerpt)
    assert excerpt in str(unit.packages)
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
    proposal = next(iter(unit.proposals.values()))
    assert proposal["state"] in {"PROPOSED", "BLOCKED"}


@pytest.mark.security
def test_cross_tenant_classification_read_is_concealed() -> None:
    asset_id = uuid4()
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email",))},
        _Source(SOURCE_ID),
    )
    start = StartClassification(_Repo(unit), _Publisher(), FixedClock(NOW))
    accepted = start.execute(
        asset_id,
        StartClassificationRequest(
            asset_version=1, classification_mode=ClassificationMode.RULE_ONLY
        ),
        idempotency_key="f005-classify-sec-0001",
        context=_context(),
    )
    classification = unit.classifications[accepted.run_id]
    run, message = _running(asset_id, classification)
    unit.operations[run.id] = run
    ExecuteClassification(_Repo(unit), FixedClock(NOW), FileGlossarySnapshot()).execute(
        run, message
    )
    other = _context("alternate-tenant")
    with pytest.raises(ResourceNotFoundError):
        GetClassificationRun(_Repo(unit)).execute(accepted.run_id, other)
    with pytest.raises(ResourceNotFoundError):
        GetClassificationProposal(_Repo(unit)).execute(accepted.run_id, other)


@pytest.mark.security
def test_v5_classification_http_conceals_cross_tenant_as_not_found() -> None:
    get_run = MagicMock()
    get_run.execute.side_effect = ResourceNotFoundError("Classification run not found")
    get_proposal = MagicMock()
    get_proposal.execute.side_effect = ResourceNotFoundError("Classification run not found")
    app = create_app(
        settings=cast(Any, _Settings()), clock=FixedClock(datetime(2026, 9, 20, tzinfo=UTC))
    )
    mount_layer1_v5_routes(
        app,
        start_classification=MagicMock(),
        get_classification_run=get_run,
        get_classification_proposal=get_proposal,
    )
    client = TestClient(app)
    headers = {
        **layer1_headers(tenant_id="alternate-tenant"),
        "Authorization": "Bearer local-test-token",
    }
    run_response = client.get(f"/api/v5/classification-runs/{RUN_ID}", headers=headers)
    proposal_response = client.get(
        f"/api/v5/classification-runs/{RUN_ID}/proposal", headers=headers
    )
    assert run_response.status_code == 404
    assert proposal_response.status_code == 404
    assert run_response.json()["code"] == "NOT_FOUND"
    assert proposal_response.json()["code"] == "NOT_FOUND"
