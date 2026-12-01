"""A complete synthetic Mongo journey through the real API and worker."""

import os
from collections.abc import Iterator

import pytest
from pymongo import MongoClient
from tests.support.datagen import commerce
from tests.support.journeys import ApiJourney
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.system, pytest.mark.timeout(300)]


@pytest.fixture(params=[1, 4], ids=["worker-default-pool-1", "worker-pool-4"])
def mongo_journey(
    system_runtime: TestRuntime, request: pytest.FixtureRequest
) -> Iterator[ApiJourney]:
    with MongoClient(os.environ["DP_TEST_MONGODB_URL"]) as client:
        data = commerce(count=3)
        for name in ("customers", "orders", "product_listings"):
            client.dp_test_source[name].delete_many({})
            client.dp_test_source[name].insert_many(data[name])
    system_runtime.start("worker", pool_size=request.param)
    system_runtime.start("beat")
    journey = ApiJourney(system_runtime)
    journey.source_prefix = "sys-pool-" + str(request.param)
    try:
        yield journey
    finally:
        journey.close()
        system_runtime.stop_process("beat")
        system_runtime.stop_process("worker")


@pytest.mark.tc("TC-SYS-001")
@pytest.mark.req("FR-01", "FR-02", "FR-03", "FR-04", "FR-05", "FR-06", "FR-10")
def test_mongo_sources_publish_process_and_release_complete_manifest(
    mongo_journey: ApiJourney,
) -> None:
    # M05 requires two sources by design; the plan's one-source SYS-001 needs this prerequisite.
    sources = [
        mongo_journey.register_and_publish_mongo(mongo_journey.source_prefix + "-" + suffix)
        for suffix in ("a", "b")
    ]
    runs = [
        str(s["processing"].get("run_id") or s["processing"].get("processing_run_id"))
        for s in sources
    ]
    assert all(run and run != "None" for run in runs), sources
    roots = list(runs)
    for run in runs:
        mongo_journey.wait_module(run, "L2-M04")
    for module, gate in [
        ("L2-M05", "entity-resolution"),
        ("L2-M06", "semantic-enrichment"),
        ("L2-M08", "quality-review"),
    ]:
        outcome = mongo_journey.open_gate(gate, runs)
        runs = outcome["run_ids"]
        assert len(runs) == len(roots), outcome
        for run in runs:
            mongo_journey.wait_module(run, module)
    reports = mongo_journey.request("GET", "/layer2/quality-review/reports")
    assert reports.get("items"), reports
    manifests = mongo_journey.request("GET", "/catalog/manifests")
    current = [item["current"] for item in manifests["items"] if item["root_run_id"] in roots]
    assert len(current) == len(runs), manifests
    assert all(item["completeness"] == "COMPLETE" for item in current), manifests
