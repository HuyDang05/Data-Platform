"""Run the real Demo-0..4 journey without printing credentials or connection locators."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from httpx import Response

from data_platform.demo.runtime import build_demo_runtime, create_demo_process

SOURCE_KEY = "supabase-demo"


def _assert_ok(response: Response, operation: str) -> dict[str, object]:
    if response.status_code >= 400:
        problem = response.json()
        code = problem.get("provider_code") or problem.get("code")
        raise RuntimeError(f"{operation} failed with HTTP {response.status_code} ({code})")
    body = response.json()
    if not isinstance(body, dict):
        raise RuntimeError(f"{operation} returned an unexpected response")
    return body


def main() -> None:
    first_runtime = build_demo_runtime()
    try:
        first_runtime.service.prepare_demo_source()
        with TestClient(create_demo_process(first_runtime)) as client:
            health = _assert_ok(client.get("/demo/api/health"), "health")
            listing = _assert_ok(client.get("/demo/api/sources"), "list sources")
            sources = listing["items"]
            source = next(
                (item for item in sources if item["source_key"] == SOURCE_KEY),
                None,
            )
            if source is None:
                source = _assert_ok(
                    client.post(
                        "/demo/api/sources",
                        headers={"Idempotency-Key": "demo-supabase-source-v1"},
                        json={
                            "source_key": SOURCE_KEY,
                            "display_name": "Supabase Demo",
                            "include_schemas": ["public"],
                        },
                    ),
                    "create source",
                )
            source_id = source["source_id"]
            validation = _assert_ok(
                client.post(f"/demo/api/sources/{source_id}/validate"),
                "validate source",
            )
            discovery = _assert_ok(
                client.post(f"/demo/api/sources/{source_id}/discover"),
                "discover source",
            )
            publication = _assert_ok(
                client.get(f"/demo/api/sources/{source_id}/publication"),
                "read publication status",
            )
            if publication["can_publish"]:
                published = _assert_ok(
                    client.post(
                        f"/demo/api/sources/{source_id}/publish",
                        headers={"Idempotency-Key": "demo-publish-v1"},
                    ),
                    "publish source",
                )
            elif publication["published_config_version"] is not None:
                published = {
                    "status": "ALREADY_PUBLISHED",
                    "published_config_version": publication["published_config_version"],
                }
            else:
                gates = ", ".join(str(gate) for gate in publication["failed_gates"])
                raise RuntimeError(f"publication remained blocked after live checks ({gates})")
    finally:
        first_runtime.close()

    second_runtime = build_demo_runtime()
    try:
        with TestClient(create_demo_process(second_runtime)) as reloaded_client:
            reloaded = _assert_ok(reloaded_client.get("/demo/api/sources"), "reload sources")
            persisted_source = next(
                (item for item in reloaded["items"] if item["source_id"] == source_id),
                None,
            )
            persisted = persisted_source is not None
            publication_persisted = (
                persisted_source is not None
                and persisted_source["lifecycle"] == "ACTIVE"
                and persisted_source["published_config_version"]
                == published["published_config_version"]
            )
    finally:
        second_runtime.close()

    if not persisted:
        raise RuntimeError("source did not survive runtime restart")
    if not publication_persisted:
        raise RuntimeError("published configuration did not survive runtime restart")
    print(
        json.dumps(
            {
                "health": health["status"],
                "validation": validation["status"],
                "schemas": len(discovery["schemas"]),
                "columns": discovery["column_count"],
                "publication": published["status"],
                "published_config_version": published["published_config_version"],
                "persisted_after_restart": persisted,
                "publication_persisted_after_restart": publication_persisted,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
