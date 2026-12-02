"""System journeys use only the public management HTTP API."""

from __future__ import annotations

import time
from collections.abc import Callable
from uuid import uuid4

import httpx

from tests.support.runtime import TestRuntime

PREFIX = "/api/management/v1"


class ApiJourney:
    def __init__(self, runtime: TestRuntime) -> None:
        self.runtime = runtime
        self.source_prefix = "sys-source"
        self.client = httpx.Client(base_url=runtime.base_url, headers=runtime.headers, timeout=30)
        #: step_run_id -> observation; filled whenever a step page is polled (PERF-004).
        self.step_observations: dict[str, dict] = {}

    def observe_steps(self, run_id: str, page: dict) -> None:
        """Record when each step was first seen in each state (resolution = polling interval)."""
        now = time.monotonic()
        for step in page.get("items", []):
            item = self.step_observations.setdefault(
                step["step_run_id"],
                dict(
                    run_id=run_id,
                    step_run_id=step["step_run_id"],
                    module=step["module_owner"],
                    operation=step.get("operation"),
                    asset_id=step.get("asset_id"),
                    asset=step.get("asset_display_name"),
                    first_seen=now,
                    seen={},
                ),
            )
            item["seen"].setdefault(step["state"], now)
            item["attempt"] = step.get("attempt")
            item["output_count"] = step.get("output_count")
            item["state"] = step["state"]

    def step_durations(self) -> list[dict]:
        """Observed RUNNING -> terminal interval per step (seconds, polling resolution)."""
        rows = []
        for item in self.step_observations.values():
            seen = item["seen"]
            start = seen.get("RUNNING", item["first_seen"])
            end = next((seen[s] for s in ("SUCCEEDED", "SKIPPED") if s in seen), None)
            if end is None:
                continue
            rows.append(
                {
                    **{k: v for k, v in item.items() if k not in {"seen", "first_seen"}},
                    "observed_running": "RUNNING" in seen,
                    "duration_seconds": round(max(end - start, 0.0), 3),
                }
            )
        return rows

    def close(self) -> None:
        self.client.close()

    def request(self, method: str, path: str, body: dict | None = None) -> dict:
        response = self.client.request(
            method, PREFIX + path, json=body, headers={"Idempotency-Key": uuid4().hex}
        )
        assert response.status_code < 400, (path, response.status_code, response.text)
        return response.json()

    def wait(self, path: str, predicate: Callable[[dict], bool], seconds: int = 90) -> dict:
        deadline = time.monotonic() + seconds
        last = {}
        while time.monotonic() < deadline:
            last = self.request("GET", path)
            if path.endswith("/steps"):
                self.observe_steps(path.split("/")[-2], last)
            assert last.get("state") not in {"FAILED", "CANCELLED", "EXPIRED"}, (path, last)
            if predicate(last):
                return last
            time.sleep(0.2)
        raise AssertionError(("Journey deadline", path, last))

    def register_and_publish_mongo(self, name: str) -> dict:
        import os
        from urllib.parse import urlsplit

        mongo = urlsplit(os.environ["DP_TEST_MONGODB_URL"])
        body = dict(
            connector_key="mongodb",
            source_key=name,
            display_name=name,
            technical_owner_id="test-operator",
            business_owner_id="test-owner",
            credential=dict(username=mongo.username, password=mongo.password, auth_source="admin"),
            endpoint=dict(srv_host="fixture.invalid.mongodb.net", database="dp_test_source"),
            scope=dict(
                database="dp_test_source",
                include_collections=["customers", "orders", "product_listings"],
            ),
        )
        return self.register_and_publish(body)

    def register_and_publish(self, body: dict) -> dict:
        source = self.request("POST", "/sources", body)
        source_id = source["source_id"]
        for action in ("validate", "discover"):
            run = self.request("POST", f"/sources/{source_id}/actions/{action}")
            self.wait("/runs/" + run["run_id"], lambda r: r["state"] == "SUCCEEDED")
        candidates = self.request("GET", "/candidates")["items"]
        candidate = next(item for item in candidates if item["source_id"] == source_id)
        candidate_id = candidate["candidate_id"]
        candidate = self.request("GET", "/candidates/" + candidate_id)
        for asset in candidate.get("assets", []):
            if asset.get("eligibility_state") == "NEEDS_REVIEW":
                candidate = self.request(
                    "POST",
                    f"/candidates/{candidate_id}/assets/{asset['asset_id']}/review",
                    dict(
                        decision="ELIGIBLE",
                        reason="Synthetic fixture",
                        expected_version=candidate["decision_version"],
                    ),
                )
        approved = self.request(
            "POST",
            f"/candidates/{candidate_id}/actions/approve",
            dict(
                reason="Synthetic fixture accepted", expected_version=candidate["decision_version"]
            ),
        )
        published = self.request(
            "POST",
            f"/candidates/{candidate_id}/actions/publish",
            dict(
                reason="Release synthetic fixture",
                expected_version=approved["expected_manifest_version"],
            ),
        )
        manifest_id = published["manifest_id"]
        processing = self.request("POST", f"/layer2/manifests/{manifest_id}/actions/process")
        runs = self.wait(
            "/layer2/runs",
            lambda page: any(item.get("source_id") == source_id for item in page["items"]),
        )
        processing = next(item for item in runs["items"] if item.get("source_id") == source_id)
        return dict(source=source, candidate=approved, publication=published, processing=processing)

    def wait_module(self, run_id: str, module: str, seconds: int = 90) -> dict:
        def completed(page: dict) -> bool:
            selected = [s for s in page["items"] if s["module_owner"] == module]
            assert not any(
                s["state"] in {"FAILED", "CANCELLED", "EXPIRED", "QUARANTINED"} for s in selected
            ), selected
            return bool(selected) and all(s["state"] in {"SUCCEEDED", "SKIPPED"} for s in selected)

        return self.wait(f"/layer2/runs/{run_id}/steps", completed, seconds)

    def open_gate(self, gate: str, run_ids: list[str]) -> dict:
        return self.request("POST", "/layer2/" + gate + "/actions/start", {"run_ids": run_ids})
