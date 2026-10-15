"""Run the real synchronous M03 PostgreSQL journey and print secret-free evidence."""

from __future__ import annotations

import json
from uuid import UUID, uuid4

from data_platform.demo.management_console import CreatePostgreSQLSourceRequest
from data_platform.demo.runtime import build_demo_runtime


def main(*, fresh_source: bool = False) -> int:
    runtime = build_demo_runtime()
    try:
        source = (
            runtime.service.create_source(
                CreatePostgreSQLSourceRequest(
                    source_key=f"m03-verify-{uuid4().hex[:8]}",
                    display_name="M03 Verification Source",
                    include_schemas=["public"],
                ),
                idempotency_key=f"verify-create-{uuid4()}",
            )
            if fresh_source
            else runtime.service.prepare_demo_source()
        )
        source_id = UUID(str(source["source_id"]))
        validation = runtime.service.validate_source(source_id)
        if validation["status"] != "AVAILABLE":
            raise RuntimeError(f"validation failed: {validation.get('error_code')}")
        discovery = runtime.service.discover_source(source_id)
        status = runtime.service.publication_status(source_id)
        publication = None
        if status["can_publish"]:
            publication = runtime.service.publish_source(
                source_id, idempotency_key=f"verify-m03-{uuid4()}"
            )
        durable = runtime.m03.latest_source_status(source_id)
        current = runtime.m03.current_manifest(source_id)
        history = runtime.m03.manifest_history(source_id, None, 50)
        print(
            json.dumps(
                {
                    "source_id": str(source_id),
                    "validation_run_id": validation["run_id"],
                    "validation_status": durable["validation_status"],
                    "discovery_run_id": discovery["run_id"],
                    "discovery_status": durable["discovery_status"],
                    "candidate_id": discovery["candidate_id"],
                    "classification": discovery["classification"],
                    "fingerprint": discovery["fingerprint"],
                    "column_count": discovery["column_count"],
                    "manifest_id": current["manifest_id"],
                    "manifest_version": current["manifest_version"],
                    "manifest_history_count": len(history["items"]),
                    "reference_id": publication["reference_id"] if publication else None,
                    "published_config_version": durable["published_config_version"],
                },
                sort_keys=True,
            )
        )
        return 0
    finally:
        runtime.close()


if __name__ == "__main__":
    import sys

    raise SystemExit(main(fresh_source="--fresh-source" in sys.argv[1:]))
