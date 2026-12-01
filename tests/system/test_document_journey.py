"""Document-to-retrieval and source-lineage journeys, entirely through the public API."""

import json
import os
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from pymongo import MongoClient
from tests.support.datagen import commerce, documents
from tests.support.journeys import ApiJourney
from tests.support.runtime import TestRuntime

from data_platform.layer4_access.m01_unified_access.public.v1 import GovernedKnowledgeResponseV1

pytestmark = [pytest.mark.system, pytest.mark.timeout(420)]


@pytest.fixture(scope="module")
def document_cohort(system_runtime: TestRuntime) -> Iterator[dict]:
    runtime = system_runtime
    original = runtime.config.read_text(encoding="utf-8")
    journey = None
    state = {"error": None}
    try:
        documents(runtime.root / "fixture-documents")
        runtime.enable_graph_fixture()
        runtime.restart_api()
        runtime.start("worker", pool_size=4)
        runtime.start("beat")
        journey = ApiJourney(runtime)
        with MongoClient(os.environ["DP_TEST_MONGODB_URL"]) as client:
            data = commerce(count=3)
            for name in ("customers", "orders", "product_listings"):
                client.dp_test_source[name].delete_many({})
                client.dp_test_source[name].insert_many(data[name])
        account = dict(
            type="service_account",
            project_id="synthetic-project",
            private_key_id="fixture-key",
            private_key="-----BEGIN PRIVATE KEY-----\nTEST\n-----END PRIVATE KEY-----\n",
            client_email="fixture@example.test",
            token_uri="https://oauth2.googleapis.com/token",  # noqa: S106 - standard OAuth URL
        )
        body = dict(
            connector_key="google-drive",
            source_key="sys-documents",
            display_name="Synthetic documents",
            technical_owner_id="test-operator",
            business_owner_id="test-owner",
            credential={"service_account_json": json.dumps(account)},
            endpoint={},
            scope={
                "root_folder_ids": ["fixture-folder"],
                "recursive": True,
                "include_mime_types": [
                    "application/pdf",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "text/plain",
                ],
            },
        )
        doc = journey.register_and_publish(body)
        mongo = journey.register_and_publish_mongo("sys-document-companion")
        roots = [doc["processing"]["root_run_id"], mongo["processing"]["root_run_id"]]
        runs = [doc["processing"]["run_id"], mongo["processing"]["run_id"]]
        for run in runs:
            journey.wait_module(run, "L2-M04")
        for module, gate in [("L2-M05", "entity-resolution"), ("L2-M06", "semantic-enrichment")]:
            outcome = journey.open_gate(gate, runs)
            runs = outcome["run_ids"]
            for run in runs:
                journey.wait_module(run, module)
        doc_run = next(
            run
            for run in runs
            if journey.request("GET", "/layer2/runs/" + run)["root_run_id"] == roots[0]
        )
        outcome = journey.open_gate("chunking-embedding", [doc_run])
        for run in outcome["run_ids"]:
            journey.wait_module(run, "L2-M07")
        runs = [*outcome["run_ids"], *[run for run in runs if run != doc_run]]
        built = journey.request("POST", "/layer2/chunking-embedding/actions/build-index")
        assert built, "M07 index build returned no result"
        # Read current lineage members after gates may have extended snapshots.
        run_page = journey.request("GET", "/layer2/runs")
        selected = {}
        for item in run_page["items"]:
            if item["root_run_id"] in roots:
                selected.setdefault(item["root_run_id"], item["run_id"])
        outcome = journey.open_gate("quality-review", list(selected.values()))
        for run in outcome["run_ids"]:
            journey.wait_module(run, "L2-M08")
        catalogue = journey.request("GET", "/catalog/manifests")
        scope = next(item for item in catalogue["items"] if item["root_run_id"] == roots[0])
        # SYS-002 requires a retrievable, cited document. M08 may exclude short documents
        # with explicit reasons, so completeness is recorded rather than forced to COMPLETE.
        diagnostics = Path(os.environ["DP_TEST_REPORT_DIR"]) / "metrics"
        diagnostics.mkdir(parents=True, exist_ok=True)
        (diagnostics / "document_journey.json").write_text(
            json.dumps(
                {"catalogue": catalogue, "index_build": built}, ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
        assert scope["current"] is not None, json.dumps(scope)
        assert scope["current"]["lifecycle"] == "PUBLISHED", json.dumps(scope)
        runtime.authorize_knowledge([scope["scope_key"]])
        state.update(journey=journey, document=doc, scope=scope, roots=roots)
    except (AssertionError, httpx.HTTPError, RuntimeError) as error:
        state["error"] = str(error)
    try:
        yield state
    finally:
        if journey is not None:
            journey.close()
        runtime.stop_process("worker")
        runtime.stop_process("beat")
        runtime.config.write_text(original, encoding="utf-8")
        runtime.restart_api()


@pytest.mark.tc("TC-SYS-002")
@pytest.mark.req("FR-05", "FR-08", "FR-09", "FR-10", "FR-12", "FR-13", "NFR-01")
def test_documents_reach_layer4_with_version_bound_citations(
    document_cohort: dict,
    system_runtime: TestRuntime,
) -> None:
    assert document_cohort["error"] is None, document_cohort["error"]
    scope = document_cohort["scope"]
    deadline = time.monotonic() + 120
    while True:
        body = dict(
            schema_version="1.0",
            request_id=str(uuid4()),
            correlation_id=str(uuid4()),
            organization_id="dp-test-org",
            purpose="ANALYTICS",
            query_mode="LEXICAL",
            text_query="refund policy",
            scope_keys=[scope["scope_key"]],
            filters=[],
            snapshot_selector={"mode": "CURRENT"},
            top_k=5,
            page_size=5,
            deadline=(datetime.now(UTC) + timedelta(seconds=30)).isoformat(),
        )
        response = httpx.post(
            system_runtime.base_url + "/api/management/v1/knowledge/query",
            headers=system_runtime.headers,
            json=body,
            timeout=35,
        )
        if response.status_code != 503 or time.monotonic() >= deadline:
            break
        time.sleep(0.5)
    assert response.status_code == 200, response.text
    answer = GovernedKnowledgeResponseV1.model_validate(response.json())
    assert answer.results and answer.citations
    assert answer.snapshot_bindings[0].manifest_id == scope["current"]["manifest_id"]
    evidence_ids = {item.evidence_id for item in answer.evidence}
    assert all(item.evidence_id in evidence_ids and item.locator for item in answer.citations)
    assert all(result.manifest_id == scope["current"]["manifest_id"] for result in answer.results)


@pytest.mark.tc("TC-SYS-005")
@pytest.mark.req("FR-14", "NFR-01")
def test_layer3_manifest_lineage_resolves_to_the_published_layer1_source(
    document_cohort: dict,
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    journey = document_cohort["journey"]
    scope = document_cohort["scope"]
    current = scope["current"]
    assets = document_cohort["document"]["candidate"]["assets"]
    expected_assets = {item["asset_id"] for item in assets}
    deadline = time.monotonic() + 90
    trace = {}
    while time.monotonic() < deadline:
        # Expand one manifest hop, then each artifact independently. The public API
        # caps a trace at 24 calls, so a wide BOTH traversal can exhaust the budget.
        page = journey.request(
            "POST",
            "/layer3/lineage",
            {
                "anchor_kind": "MANIFEST",
                "anchor_id": f"m08-manifest:{current['manifest_id']}@{current['version']}",
                "direction": "BOTH",
                "depth": 1,
            },
        )
        artifacts = [node for node in page["nodes"] if node["kind"] == "ARTIFACT"]
        sources = []
        for artifact in artifacts:
            trace = journey.request(
                "POST",
                "/layer3/lineage",
                {
                    "anchor_kind": "ARTIFACT",
                    "anchor_id": artifact["public_id"],
                    "direction": "DOWNSTREAM",
                    "depth": 1,
                },
            )
            sources.extend(node for node in trace["nodes"] if node["kind"] == "SOURCE_REFERENCE")
        matches = [
            node
            for node in sources
            if node.get("safe_metadata", {}).get("source_asset_id") in expected_assets
        ]
        if matches and all(node["state"] == "VERIFIED" for node in matches):
            assert all(node["safe_metadata"]["provider"] != "UNRESOLVED" for node in matches)
            return
        time.sleep(0.5)
    pytest.fail(
        "Published Layer 1 asset missing from verified public lineage: " + json.dumps(trace)
    )
