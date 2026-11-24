"""Run the repeatable local-business acceptance journeys through public HTTP APIs."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

BASE_URL = "http://127.0.0.1:8000"
TOKEN = "local-business-token"  # noqa: S105 - documented local-only credential


def request(
    method: str, path: str, *, body: dict[str, Any] | None = None, key: str = ""
) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if path.startswith("/api/management/v2"):
        headers["Authorization"] = f"Bearer {TOKEN}"
    if key:
        headers["Idempotency-Key"] = key
    payload = None if body is None else json.dumps(body).encode()
    message = urllib.request.Request(  # noqa: S310 - fixed loopback demo endpoint
        BASE_URL + path, data=payload, headers=headers, method=method
    )
    with urllib.request.urlopen(message, timeout=10) as response:  # noqa: S310
        return json.loads(response.read())


def main() -> None:
    results: dict[str, Any] = {}
    for journey in ("automatic", "document", "review", "negative"):
        results[journey] = request(
            "POST",
            f"/api/management/v1/layer2/local-business/journeys/{journey}",
            key=f"documented-{journey}-v1",
        )
    tasks = request("GET", "/api/management/v2/layer2/review-tasks?organization_id=local-demo")[
        "items"
    ]
    task = next(item for item in tasks if item["root_run_id"] == results["review"]["run_id"])
    if task["state"] == "OPEN":
        task = request(
            "POST",
            f"/api/management/v2/layer2/review-tasks/{task['task_id']}/claim",
            body={
                "organization_id": "local-demo",
                "expected_task_version": task["version"],
                "lease_id": "documented-local-lease",
            },
        )
    if task["state"] == "CLAIMED":
        results["review_decision"] = request(
            "POST",
            f"/api/management/v2/layer2/review-tasks/{task['task_id']}/decisions",
            body={
                "organization_id": "local-demo",
                "expected_task_version": task["version"],
                "lease_id": task["lease_id"],
                "decision": "APPROVE",
                "reason_code": "LOCAL_REVIEW_APPROVED",
            },
            key="documented-review-decision-v1",
        )
    results["review"] = request(
        "GET", f"/api/management/v1/layer2/runs/{results['review']['run_id']}"
    )
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
