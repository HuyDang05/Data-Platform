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
from tests.support.task_timing import summarize

from data_platform.layer4_access.m01_unified_access.public.v1 import GovernedKnowledgeResponseV1

pytestmark = [pytest.mark.system, pytest.mark.timeout(420)]


@pytest.fixture(scope="module")
def document_cohort(system_runtime: TestRuntime) -> Iterator[dict]:
    runtime = system_runtime
    original = runtime.config.read_text(encoding="utf-8")
    journey = None
    state = {"error": None, "log_offset": 0}
    try:
        documents(runtime.root / "fixture-documents")
        runtime.enable_graph_fixture()
        runtime.restart_api()
        state["log_offset"] = runtime.log_offset()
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


#: Content tables of Layer 3 and how a row is tied to a manifest membership.
_CURATED_CONTENT = (
    "m01_curated_objects",
    "m01_document_element_versions",
    "m01_entity_member_versions",
    "m01_record_versions",
    "m01_semantic_fact_versions",
)


@pytest.mark.tc("TC-L3-011")
@pytest.mark.req("NFR-02")
def test_every_layer3_content_row_belongs_to_a_published_manifest(
    document_cohort: dict, system_runtime: TestRuntime
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    from sqlalchemy import create_engine, text

    orphan = (
        "SELECT count(*) FROM layer3_curated.{table} v WHERE NOT EXISTS ("
        "SELECT 1 FROM layer3_curated.m01_memberships m WHERE m.organization_id = v.organization_id"
        " AND m.artifact_id = v.artifact_id AND m.artifact_version = v.artifact_version)"
    )
    engine = create_engine(system_runtime.url, hide_parameters=True)
    counts = {}
    try:
        with engine.connect() as connection:
            for table in _CURATED_CONTENT:
                total = connection.execute(
                    text(f"SELECT count(*) FROM layer3_curated.{table}")  # noqa: S608 - constant
                ).scalar_one()
                orphans = connection.execute(text(orphan.format(table=table))).scalar_one()
                counts[table] = (total, orphans)
            chunks = connection.execute(
                text(
                    "SELECT count(*), count(*) FILTER (WHERE NOT EXISTS ("
                    "SELECT 1 FROM layer3_vector.m02_memberships m"
                    " WHERE m.organization_id = c.organization_id AND m.item_kind = 'CHUNK'"
                    " AND m.item_id = c.chunk_id AND m.item_version = c.chunk_version))"
                    " FROM layer3_vector.m02_chunk_versions c"
                )
            ).one()
            counts["m02_chunk_versions"] = tuple(chunks)
            unknown_manifests = connection.execute(
                text(
                    "SELECT count(DISTINCT m.manifest_id) FROM ("
                    " SELECT manifest_id FROM layer3_curated.m01_memberships"
                    " UNION SELECT manifest_id FROM layer3_vector.m02_memberships) m"
                    " WHERE NOT EXISTS (SELECT 1 FROM layer3_catalog.m04_manifests c"
                    " WHERE c.manifest_id = m.manifest_id)"
                )
            ).scalar_one()
    finally:
        engine.dispose()
    report = Path(os.environ.get("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    report.mkdir(parents=True, exist_ok=True)
    (report / "layer3_content_bindings.json").write_text(
        json.dumps(
            {"tables": counts, "memberships_outside_m08_catalog": unknown_manifests}, indent=2
        ),
        encoding="utf-8",
    )
    # Documents are served from the vector store; records and entities from the curated store.
    assert counts["m02_chunk_versions"][0] > 0
    assert sum(total for table, (total, _) in counts.items() if table.startswith("m01_")) > 0
    assert {table: orphans for table, (_, orphans) in counts.items() if orphans} == {}
    assert unknown_manifests == 0


def _knowledge(runtime: TestRuntime, scope_key: str, selector: dict) -> httpx.Response:
    body = dict(
        schema_version="1.0",
        request_id=str(uuid4()),
        correlation_id=str(uuid4()),
        organization_id="dp-test-org",
        purpose="ANALYTICS",
        query_mode="LEXICAL",
        text_query="refund policy",
        scope_keys=[scope_key],
        filters=[],
        snapshot_selector=selector,
        top_k=5,
        page_size=5,
        deadline=(datetime.now(UTC) + timedelta(seconds=30)).isoformat(),
    )
    return httpx.post(
        runtime.base_url + "/api/management/v1/knowledge/query",
        headers=runtime.headers,
        json=body,
        timeout=35,
    )


def _scope(journey: ApiJourney, root: str) -> dict:
    return next(
        item
        for item in journey.request("GET", "/catalog/manifests")["items"]
        if item["root_run_id"] == root
    )


def _metrics() -> Path:
    path = Path(os.environ.get("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.mark.tc("TC-SYS-004")
@pytest.mark.req("FR-11", "FR-12", "FR-13", "NFR-01")
def test_review_decision_publishes_v2_and_pinned_queries_are_refused(
    document_cohort: dict, system_runtime: TestRuntime
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    journey: ApiJourney = document_cohort["journey"]
    root = document_cohort["roots"][0]
    assets = {item["asset_id"] for item in document_cohort["document"]["candidate"]["assets"]}
    before = _scope(journey, root)
    v1 = before["current"]
    v1_detail = journey.request("GET", f"/layer2/quality-review/manifests/{v1['manifest_id']}")
    items = journey.request("GET", "/layer2/quality-review/review-items?state=OPEN&limit=200")
    item = next((i for i in items["items"] if i["asset_id"] in assets), None)
    assert item is not None, ("no open M08 review item for the document scope", items["counts"])
    decided = journey.request(
        "POST",
        f"/layer2/quality-review/review-items/{item['requirement_id']}/decision",
        {"action": "APPROVE", "reason": "TC-SYS-004: reviewer confirms the M06 result"},
    )
    started = time.monotonic()
    deadline = started + 120
    detail = decided
    while detail.get("effect_state") != "APPLIED" and time.monotonic() < deadline:
        time.sleep(0.5)
        detail = journey.request(
            "GET", f"/layer2/quality-review/review-items/{item['requirement_id']}"
        )
    assert detail.get("effect_state") == "APPLIED", detail
    latest = next(
        run["run_id"]
        for run in journey.request("GET", "/layer2/runs")["items"]
        if run["root_run_id"] == root
    )
    for run in journey.open_gate("quality-review", [latest])["run_ids"]:
        journey.wait_module(run, "L2-M08", seconds=180)
    deadline = time.monotonic() + 180
    after = _scope(journey, root)
    while time.monotonic() < deadline and not (
        after["current"]["version"] > v1["version"]
        and (after.get("layer3_head") or {}).get("manifest_id") == after["current"]["manifest_id"]
    ):
        time.sleep(1)
        after = _scope(journey, root)
    v2 = after["current"]
    lag = time.monotonic() - started
    assert v2["version"] == v1["version"] + 1, after
    assert v2["manifest_stats"]["semantic_review_pending"] == (
        v1["manifest_stats"]["semantic_review_pending"] - 1
    ), (v1["manifest_stats"], v2["manifest_stats"])
    assert (after.get("layer3_head") or {}).get("manifest_id") == v2["manifest_id"], after
    # Layer 4 CURRENT follows the advanced pointer; PINNED to v1 keeps answering from v1.
    deadline = time.monotonic() + 120
    while True:
        current = _knowledge(system_runtime, before["scope_key"], {"mode": "CURRENT"})
        bound = current.json().get("snapshot_bindings", [{}]) if current.status_code == 200 else []
        if (bound and bound[0].get("manifest_id") == v2["manifest_id"]) or (
            time.monotonic() >= deadline
        ):
            break
        time.sleep(1)
    assert current.status_code == 200, current.text
    now = GovernedKnowledgeResponseV1.model_validate(current.json())
    assert now.snapshot_bindings[0].manifest_id == v2["manifest_id"]
    pin = dict(
        scope_key=before["scope_key"],
        manifest_id=v1["manifest_id"],
        manifest_version=v1["version"],
        manifest_checksum=v1_detail["checksum"],
    )
    pinned = _knowledge(system_runtime, before["scope_key"], {"mode": "PINNED", "pins": [pin]})
    # PINNED is not served by this deployment (decision recorded in the test report): it must be
    # refused explicitly, never answered from the CURRENT v2 snapshot.
    assert pinned.status_code == 503, pinned.text
    assert "SNAPSHOT_UNAVAILABLE" in pinned.text, pinned.text
    (_metrics() / "release_v2.json").write_text(
        json.dumps(
            {
                "v1": {k: v1[k] for k in ("manifest_id", "version", "completeness")},
                "v2": {k: v2[k] for k in ("manifest_id", "version", "completeness")},
                "v1_stats": v1["manifest_stats"],
                "v2_stats": v2["manifest_stats"],
                "decision_to_layer3_head_seconds": round(lag, 2),
                "current_results": len(now.results),
                "pinned_v1_query": f"refused {pinned.status_code} L4_SNAPSHOT_UNAVAILABLE",
            },
            indent=2,
        ),
        encoding="utf-8",
    )


@pytest.mark.tc("TC-PERF-007")
@pytest.mark.req("NFR-06")
def test_layer3_materialization_time_is_reported_per_module(
    document_cohort: dict, system_runtime: TestRuntime
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    from tests.reporting.catalog import write_csv

    response = httpx.get(
        system_runtime.base_url + "/api/management/v1/layer3/status",
        headers={**system_runtime.headers, "X-Correlation-ID": str(uuid4())},
        timeout=30,
    )
    assert response.status_code == 200, response.text
    status = response.json()
    journey: ApiJourney = document_cohort["journey"]
    # M08 publication instant of every manifest version (catalog history).
    published = {}
    for item in journey.request("GET", "/catalog/manifests")["items"]:
        for version in [item.get("current") or {}, *(item.get("versions") or [])]:
            if version.get("manifest_id") and version.get("evaluated_at"):
                published[version["manifest_id"]] = datetime.fromisoformat(version["evaluated_at"])
    rows = []
    for job in status["jobs"]:
        created = datetime.fromisoformat(job["created_at"])
        updated = datetime.fromisoformat(job["updated_at"])
        start = published.get(job["manifest_id"])
        rows.append(
            dict(
                manifest_id=job["manifest_id"],
                manifest_version=job["manifest_version"],
                state=job["state"],
                planned_entries=job["planned_entry_count"],
                job_seconds=round((updated - created).total_seconds(), 3),
                publish_to_completed_seconds=(
                    None if start is None else round((updated - start).total_seconds(), 3)
                ),
                **{
                    f"{store['store_module']}_verified": f"{store['verified']}/{store['total']}"
                    for store in job["stores"]
                },
            )
        )
    write_csv(_metrics() / "layer3_materialization.csv", rows)
    modules = summarize(system_runtime.task_durations(document_cohort["log_offset"]), layer="L3")
    write_csv(_metrics() / "layer3_module_tasks.csv", modules or [{}])
    (_metrics() / "layer3_status.json").write_text(
        json.dumps(
            {
                key: status[key]
                for key in (
                    "publish_to_receipt_lag_ms",
                    "publish_to_current_lag_ms",
                    "store_health",
                )
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    completed = [row for row in rows if row["state"] == "COMPLETED"]
    assert completed, rows
    assert {"L3-M01", "L3-M02", "L3-M04"} <= {row["module"] for row in modules}, modules
    # publish_to_*_lag_ms of the status view is not computed by L3-M04 (always null); the lag
    # is therefore measured here from M08 evaluated_at to the completed L3 job.
    assert any(row["publish_to_completed_seconds"] is not None for row in completed), rows


_GRAPH_STATE = """
MATCH (n) WHERE n.organization_id = $org
WITH labels(n)[0] AS label, n
RETURN label, count(n) AS nodes,
       collect(CASE WHEN label = 'CurrentScopeProjection'
                    THEN [n.scope_key, n.manifest_id] END) AS projections
"""


def _graph_state(driver) -> dict:  # noqa: ANN001 - neo4j.Driver
    records = driver.execute_query(_GRAPH_STATE, org="dp-test-org").records
    counts = {record["label"]: record["nodes"] for record in records}
    projections = {
        scope: manifest
        for record in records
        for pair in record["projections"]
        if pair
        for scope, manifest in [pair]
    }
    members = {
        record["manifest"]: record["members"]
        for record in driver.execute_query(
            "MATCH (m:GraphManifest {organization_id: $org})-[:CONTAINS]->(x)"
            " RETURN m.manifest_id AS manifest, count(x) AS members",
            org="dp-test-org",
        ).records
    }
    return {"counts": counts, "projections": projections, "members": members}


@pytest.mark.tc("TC-L3-010")
@pytest.mark.req("NFR-03")
def test_graph_is_rebuilt_by_resync_after_graph_data_loss(
    document_cohort: dict, system_runtime: TestRuntime
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    from urllib.parse import urlsplit

    from neo4j import GraphDatabase

    address = urlsplit(os.environ["DP_TEST_NEO4J_URL"])
    journey: ApiJourney = document_cohort["journey"]
    scopes = [_scope(journey, root) for root in document_cohort["roots"]]
    heads = {
        item["scope_key"]: (item.get("layer3_head") or {}).get("manifest_id") for item in scopes
    }
    accepted, after = [], {}
    with GraphDatabase.driver(
        f"bolt://127.0.0.1:{address.port}", auth=(address.username, address.password)
    ) as driver:
        before = _graph_state(driver)
        assert before["counts"].get("GraphEntity", 0) > 0, before
        # Total loss of this organization's graph (all labels, including projections).
        driver.execute_query(
            "MATCH (n) WHERE n.organization_id = $org DETACH DELETE n", org="dp-test-org"
        )
        assert _graph_state(driver)["counts"] == {}
        started = time.monotonic()
        for item in scopes:
            response = httpx.post(
                system_runtime.base_url + "/api/management/v1/layer3/resync",
                headers={
                    **system_runtime.headers,
                    "X-Correlation-ID": str(uuid4()),
                    "Idempotency-Key": uuid4().hex,
                },
                json={
                    "mode": "REPAIR",
                    "reason_code": "TC_L3_010_GRAPH_LOSS",
                    "scope_key": item["scope_key"],
                },
                timeout=30,
            )
            assert response.status_code == 202, response.text
            accepted.append(response.json())
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            after = _graph_state(driver)
            if all(
                after["projections"].get(scope) == head for scope, head in heads.items()
            ) and all(
                after["members"].get(head, 0) == before["members"].get(head, 0) > 0
                for head in heads.values()
            ):
                break
            time.sleep(2)
        seconds = time.monotonic() - started
    (_metrics() / "graph_resync.json").write_text(
        json.dumps(
            {
                "before": before,
                "after": after,
                "layer3_heads": heads,
                "rebuild_seconds": round(seconds, 1),
                "resync": accepted,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    # REPAIR rebuilds the current manifest of each scope (older versions are not restored).
    for head in heads.values():
        assert 0 < after["members"].get(head, 0) == before["members"].get(head, 0), (head, after)
    assert {scope: after["projections"].get(scope) for scope in heads} == heads, after


@pytest.mark.tc("TC-PERF-004")
@pytest.mark.req("NFR-06")
def test_document_steps_throughput_is_measured(
    document_cohort: dict, system_runtime: TestRuntime
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    from tests.reporting.catalog import write_csv

    files = len(list((system_runtime.root / "fixture-documents").iterdir()))
    summary = summarize(
        system_runtime.task_durations(document_cohort["log_offset"]),
        layer="L2",
        units={"L2-M03": files},
        unit_name="documents",
    )
    for row in summary:
        if row.get("documents_per_worker_second"):
            row["documents_per_minute"] = round(row["documents_per_worker_second"] * 60, 1)
    write_csv(_metrics() / "layer2_document_throughput.csv", summary)
    assert any(row["module"] == "L2-M03" for row in summary), summary


def _discovered_ids(journey: ApiJourney) -> dict[str, str]:
    """Identifiers of real objects created by the cohort, keyed by OpenAPI path parameter."""
    ids: dict[str, str] = {}

    def first(path: str, key: str) -> str | None:
        try:
            page = journey.request("GET", path)
        except AssertionError:
            return None
        items = page.get("items") or []
        return str(items[0][key]) if items and items[0].get(key) else None

    for name, path, key in [
        ("run_id", "/layer2/runs", "run_id"),
        ("source_id", "/sources", "source_id"),
        ("candidate_id", "/candidates", "candidate_id"),
        ("connector_key", "/connectors", "connector_key"),
        ("report_id", "/layer2/quality-review/reports", "report_id"),
        ("requirement_id", "/layer2/quality-review/review-items", "requirement_id"),
        ("entity_id", "/layer2/entity-resolution/explorer/entities", "entity_id"),
        ("chunk_set_id", "/layer2/chunking-embedding/documents", "chunk_set_id"),
        ("asset_id", "/layer2/chunking-embedding/documents", "asset_id"),
    ]:
        value = first(path, key)
        if value:
            ids[name] = value
    manifests = journey.request("GET", "/catalog/manifests")["items"]
    current = next((m["current"] for m in manifests if m.get("current")), None)
    if current:
        ids["manifest_id"] = current["manifest_id"]
    return ids


@pytest.mark.tc("TC-L5-001", "TC-L5-003")
@pytest.mark.req("FR-15", "NFR-05")
def test_every_management_read_endpoint_answers_without_server_error(
    document_cohort: dict, system_runtime: TestRuntime
) -> None:
    if document_cohort["error"] is not None:
        pytest.skip("BLOCKED: prerequisite TC-SYS-002 failed: " + document_cohort["error"][:500])
    import re

    from fastapi import FastAPI
    from tests.reporting.catalog import write_csv

    from data_platform.layer5_management.m01_management_gateway.api import create_management_router

    app = FastAPI()
    app.include_router(create_management_router())
    paths = app.openapi()["paths"]
    journey: ApiJourney = document_cohort["journey"]
    ids = _discovered_ids(journey)
    rows = []
    for path, item in sorted(paths.items()):
        operation = item.get("get")
        if operation is None or "{capability" in path:
            continue
        params = operation.get("parameters", [])
        required_query = [p for p in params if p["in"] == "query" and p.get("required")]
        wanted = re.findall(r"{(\w+)}", path)
        if any(name not in ids for name in wanted):
            rows.append(dict(path=path, status="SKIPPED", reason="no object to address"))
            continue
        url = path
        for name in wanted:
            url = url.replace("{" + name + "}", ids[name])
        query = {p["name"]: "refund" for p in required_query}
        response = journey.client.get(url, params=query, headers={"X-Correlation-ID": str(uuid4())})
        rows.append(dict(path=path, status=response.status_code, reason=""))
    write_csv(_metrics() / "read_surface.csv", rows)
    errors = [
        r
        for r in rows
        if isinstance(r["status"], int) and r["status"] >= 500 and r["status"] != 503
    ]
    assert len(rows) > 40 and not errors, errors
    answered = [r for r in rows if r["status"] == 200]
    assert len(answered) >= 25, rows
