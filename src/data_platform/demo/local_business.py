"""Durable, deterministic Layer 2 business runtime for local development.

The profile deliberately uses SQLite and deterministic algorithms.  It is not a
production-like model or transport.  M01 dispatches owner work through the public
``ProcessingStepCommandV1``/``ProcessingStepStatusV1`` protocol and stores every
projection needed by the management UI.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from fastapi import FastAPI, Header, HTTPException, Query, Request

from data_platform.layer2.chunking_embedding.domain.embeddings import (
    EmbeddingRequestItem,
    EmbeddingResponseItem,
    ItemResultState,
)
from data_platform.layer2.chunking_embedding.infrastructure.embedding.local_runtime import (
    LocalRuntimeEmbeddingProvider,
)
from data_platform.layer2.chunking_embedding.ports.embedding import ProviderBatch, ProviderResponse
from data_platform.layer2.processing_workflow.public.v1 import (
    CorrelationV1,
    ImmutableArtifactReferenceV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
    WorkflowContextV1,
)

ORGANIZATION_ID = "local-demo"
LOCAL_TOKEN = "local-business-token"  # noqa: S105 - documented local-only credential
EXECUTION_KIND = "LOCAL_DETERMINISTIC"
MODULE_OPERATIONS = {
    "L2-M04": "NORMALIZE_DATA",
    "L2-M05": "RESOLVE_ENTITIES",
    "L2-M06": "EXTRACT_SEMANTICS",
    "L2-M07": "CHUNK_AND_EMBED",
    "L2-M08": "VALIDATE_QUALITY",
}
LocalModule = Literal["L2-M04", "L2-M05", "L2-M06", "L2-M07", "L2-M08"]
LegacyModule = Literal["L2-M02", "L2-M03"]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _digest(value: object) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def _uuid(value: str) -> UUID:
    return UUID(value)


class LocalBusinessRuntime:
    """Owner-safe local composition and durable read-model store."""

    def __init__(self, database: Path) -> None:
        self.database = database
        self.embedding_provider = LocalRuntimeEmbeddingProvider(
            self._run_embedding_batch,
            profile_fingerprint="local-deterministic-v1",
            runtime_revision="sha256-v1",
        )
        database.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _migrate(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS objects (
                    kind TEXT NOT NULL, object_id TEXT NOT NULL,
                    organization_id TEXT NOT NULL, run_id TEXT,
                    payload TEXT NOT NULL, created_at TEXT NOT NULL,
                    PRIMARY KEY(kind, object_id)
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS idempotency (
                    scope TEXT NOT NULL, key TEXT NOT NULL, response TEXT NOT NULL,
                    PRIMARY KEY(scope, key)
                )"""
            )

    def _put(self, kind: str, object_id: str, payload: dict[str, Any], run_id: str = "") -> None:
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO objects(kind,object_id,organization_id,run_id,payload,created_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(kind,object_id) DO UPDATE SET payload=excluded.payload""",
                (kind, object_id, ORGANIZATION_ID, run_id, json.dumps(payload), _now()),
            )

    def _get(self, kind: str, object_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM objects WHERE kind=? AND object_id=?",
                (kind, object_id),
            ).fetchone()
        return None if row is None else json.loads(row["payload"])

    def _list(self, kind: str, run_id: str = "") -> list[dict[str, Any]]:
        query = "SELECT payload FROM objects WHERE kind=?"
        parameters: tuple[str, ...] = (kind,)
        if run_id:
            query += " AND run_id=?"
            parameters = (kind, run_id)
        query += " ORDER BY created_at, object_id"
        with self._connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def _idempotent(self, scope: str, key: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT response FROM idempotency WHERE scope=? AND key=?", (scope, key)
            ).fetchone()
        return None if row is None else json.loads(row["response"])

    def _remember(self, scope: str, key: str, response: dict[str, Any]) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO idempotency(scope,key,response) VALUES(?,?,?)",
                (scope, key, json.dumps(response)),
            )

    def capabilities(self) -> dict[str, Any]:
        modules: dict[str, Any] = {}
        for number in range(1, 9):
            module = f"L2-M{number:02d}"
            modules[module] = {
                "implemented": True,
                "enabled": True,
                "configured": True,
                "worker_ready": True,
                "execution_kind": EXECUTION_KIND,
                "blocking_reason": None,
            }
        modules["L2-M08"].update(
            review_commands_ready=True,
            publication_commands_ready=True,
            final_publication_available=True,
        )
        return {"modules": modules, "reason_messages_vi": {}}

    def submit_journey(
        self,
        journey: Literal["automatic", "document", "review", "negative"],
        idempotency_key: str,
    ) -> dict[str, Any]:
        remembered = self._idempotent("journey", idempotency_key)
        if remembered is not None:
            return remembered
        run_id = str(uuid4())
        asset_id = str(uuid4())
        started = _now()
        is_document = journey == "document"
        run: dict[str, Any] = {
            "run_id": run_id,
            "root_run_id": run_id,
            "replay_of_run_id": None,
            "correlation_id": str(uuid4()),
            "state": "RUNNING",
            "completion_label": None,
            "revision": 1,
            "source_id": "local-synthetic-source",
            "source_display_name": "Local synthetic source",
            "manifest_id": None,
            "manifest_version": None,
            "policy_id": "local-business-full",
            "policy_version": "1.0",
            "workflow_profile": "LOCAL_BUSINESS",
            "generation": 1,
            "deadline_at": (datetime.now(UTC) + timedelta(minutes=10)).isoformat(),
            "step_counts": {},
            "current_modules": [],
            "asset_count": 1,
            "normalized_outputs": 0,
            "entity_outputs": 0,
            "needs_review": 0,
            "attempt_number": 1,
            "attempt_count": 1,
            "is_latest_attempt": True,
            "is_historical": False,
            "partial_output_count": 0,
            "started_at": started,
            "updated_at": started,
            "finished_at": None,
            "duration_seconds": None,
            "links": {},
        }
        self._put("run", run_id, run, run_id)
        asset: dict[str, Any] = {
            "asset_id": asset_id,
            "display_name": "synthetic-document.txt" if is_document else "synthetic-customers.json",
            "provider_asset_id": asset_id,
            "safe_provider_path": "local://synthetic/asset",
            "source_display_name": "Local synthetic source",
            "data_kind": "DOCUMENT" if is_document else "STRUCTURED",
            "mime_type": "text/plain" if is_document else "application/json",
            "provider_version": "1",
            "checksum": _digest([journey, asset_id]),
            "size": 256,
            "route": "M03_DOCUMENT" if is_document else "M02_STRUCTURED",
            "route_label": "Document extraction" if is_document else "Structured ingestion",
            "branch_status": "RUNNING",
            "current_or_failed_module": None,
            "step_states": {},
            "step_summary": [],
            "output_count": 0,
            "normalized_output_count": 0,
            "entity_output_count": 0,
        }
        self._put("asset", asset_id, asset, run_id)
        seed = self._artifact(run_id, asset_id, "SOURCE_HANDOFF", {"journey": journey})
        modules: list[LegacyModule | LocalModule] = [
            "L2-M03" if is_document else "L2-M02",
            "L2-M04",
        ]
        if not is_document:
            modules.append("L2-M05")
        modules.extend(["L2-M06"])
        if is_document:
            modules.append("L2-M07")
        modules.append("L2-M08")
        current = seed
        for module in modules:
            if module in {"L2-M02", "L2-M03"}:
                current = self._legacy_local_step(run, asset, module, current)
                continue
            current = self._dispatch(run, asset, cast(LocalModule, module), current, journey)
            if run["state"] in {"WAITING_REVIEW", "FAILED"}:
                break
        self._put("asset", asset_id, asset, run_id)
        self._put("run", run_id, run, run_id)
        response = self.run(run_id)
        self._remember("journey", idempotency_key, response)
        return response

    def _artifact(
        self, run_id: str, asset_id: str, kind: str, content: object
    ) -> ImmutableArtifactReferenceV1:
        return ImmutableArtifactReferenceV1(
            artifact_id=uuid4(),
            artifact_kind=kind,
            artifact_version=1,
            checksum_sha256=_digest(content),
        )

    def _legacy_local_step(
        self,
        run: dict[str, Any],
        asset: dict[str, Any],
        module: LegacyModule,
        input_artifact: ImmutableArtifactReferenceV1,
    ) -> ImmutableArtifactReferenceV1:
        output_kind = "EXTRACTED_TEXT" if module == "L2-M03" else "INGESTED_RECORDS"
        output = self._artifact(run["run_id"], asset["asset_id"], output_kind, input_artifact)
        self._record_step(run, asset, module, "SUCCEEDED", output)
        return output

    def _dispatch(
        self,
        run: dict[str, Any],
        asset: dict[str, Any],
        module: LocalModule,
        input_artifact: ImmutableArtifactReferenceV1,
        journey: str,
    ) -> ImmutableArtifactReferenceV1:
        command_id = uuid4()
        step_run_id = uuid4()
        context = WorkflowContextV1(
            organization_id=ORGANIZATION_ID,
            run_id=_uuid(run["run_id"]),
            step_run_id=step_run_id,
            snapshot_id=uuid4(),
            snapshot_checksum=_digest([run["run_id"], run["generation"]]),
            policy_id=run["policy_id"],
            policy_version=run["policy_version"],
            deadline_at=datetime.now(UTC) + timedelta(minutes=5),
            correlation=CorrelationV1(correlation_id=_uuid(run["correlation_id"])),
        )
        command = ProcessingStepCommandV1(
            command_id=command_id,
            target_module=module,
            operation=cast(Any, MODULE_OPERATIONS[module]),
            context=context,
            attempt=1,
            max_attempts=3,
            fencing_token=run["generation"],
            lease_expires_at=datetime.now(UTC) + timedelta(minutes=2),
            idempotency_key=_digest([run["run_id"], module]),
            semantic_effect_key=_digest([run["run_id"], module, input_artifact.artifact_id]),
            source_handoff=None,
            input_artifacts=(input_artifact,),
            checkpoint=None,
        )
        self._put("command", str(command_id), command.model_dump(mode="json"), run["run_id"])
        if module == "L2-M06":
            output = self._run_semantics(run, asset, journey, input_artifact)
        elif module == "L2-M07":
            output = self._run_chunks(run, asset, input_artifact)
        elif module == "L2-M08":
            output = self._run_quality(run, asset, journey, input_artifact)
        else:
            output = self._artifact(run["run_id"], asset["asset_id"], "NORMALIZED_DATA", command)
        waiting = run["state"] == "WAITING_REVIEW"
        failed = run["state"] == "FAILED"
        state: Literal["CHECKPOINTED", "NON_RETRYABLE_FAILED", "SUCCEEDED"] = (
            "CHECKPOINTED" if waiting else "NON_RETRYABLE_FAILED" if failed else "SUCCEEDED"
        )
        status = ProcessingStepStatusV1(
            status_id=uuid4(),
            command_id=command_id,
            organization_id=ORGANIZATION_ID,
            run_id=_uuid(run["run_id"]),
            step_run_id=step_run_id,
            producer_module=module,
            state=state,
            attempt=1,
            fencing_token=run["generation"],
            retryable=False,
            reason_code="L2-QUALITY-GATE-FAILED" if failed else None,
            checkpoint=None,
            output_artifacts=() if waiting or failed else (output,),
            evidence=(),
            effect_receipt_id=None
            if waiting or failed
            else _digest([command_id, output.artifact_id]),
            occurred_at=datetime.now(UTC),
            correlation=context.correlation,
        )
        self._put("status", str(status.status_id), status.model_dump(mode="json"), run["run_id"])
        self._record_step(run, asset, module, state, output)
        return output

    def _run_semantics(
        self,
        run: dict[str, Any],
        asset: dict[str, Any],
        journey: str,
        input_artifact: ImmutableArtifactReferenceV1,
    ) -> ImmutableArtifactReferenceV1:
        semantic_id = str(uuid4())
        confidence = 6200 if journey == "review" else 9600
        semantic = {
            "semantic_id": semantic_id,
            "run_id": run["run_id"],
            "asset_id": asset["asset_id"],
            "kind": "FACT",
            "fact_type": "CUSTOMER_STATUS",
            "relation_type": None,
            "subject": "synthetic-customer",
            "predicate": "has_status",
            "object": "active",
            "confidence_bp": confidence,
            "polarity": "POSITIVE",
            "status": "REVIEW_REQUIRED" if journey == "review" else "ACCEPTED",
            "review_required": journey == "review",
            "evidence": {
                "reference": f"local://evidence/{semantic_id}",
                "redaction": "RAW_CONTENT_OMITTED",
                "checksum": input_artifact.checksum_sha256,
            },
            "checksum": _digest([semantic_id, confidence, input_artifact.checksum_sha256]),
            "created_at": _now(),
        }
        self._put("semantic", semantic_id, semantic, run["run_id"])
        run["links"]["semantics"] = "/layer2/semantics"
        return self._artifact(run["run_id"], asset["asset_id"], "SEMANTIC_GRAPH", semantic)

    @staticmethod
    def _embedding(input_hash: str) -> tuple[float, ...]:
        raw = bytes.fromhex(input_hash)[:8]
        vector = [float(value - 127) for value in raw]
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return tuple(value / norm for value in vector)

    @classmethod
    def _run_embedding_batch(cls, batch: ProviderBatch) -> ProviderResponse:
        return ProviderResponse(
            request_id=batch.request_id,
            profile_fingerprint=batch.profile_fingerprint,
            items=tuple(
                EmbeddingResponseItem(
                    item_id=item.item_id,
                    state=ItemResultState.VECTOR,
                    vector=cls._embedding(item.input_hash),
                )
                for item in batch.items
            ),
        )

    def _run_chunks(
        self,
        run: dict[str, Any],
        asset: dict[str, Any],
        input_artifact: ImmutableArtifactReferenceV1,
    ) -> ImmutableArtifactReferenceV1:
        chunk_id = str(uuid4())
        text = "Synthetic local document with stable business facts and source mapping."
        input_hash = _digest(text)
        response = self.embedding_provider.embed(
            ProviderBatch(
                request_id=str(uuid4()),
                profile_fingerprint="local-deterministic-v1",
                items=(
                    EmbeddingRequestItem(
                        item_id=chunk_id,
                        input_hash=input_hash,
                        token_count=len(text.split()),
                        byte_count=len(text.encode()),
                    ),
                ),
                deadline=datetime.now(UTC) + timedelta(seconds=60),
            )
        )
        vector = response.items[0].vector
        if vector is None or not all(math.isfinite(value) for value in vector):
            raise RuntimeError("local deterministic embedding integrity failure")
        chunk = {
            "chunk_id": chunk_id,
            "run_id": run["run_id"],
            "asset_id": asset["asset_id"],
            "ordinal": 0,
            "parent_chunk_id": None,
            "hierarchy_path": ["document", "section-1", "chunk-0"],
            "source_mapping": {
                "start": 0,
                "end": len(text),
                "source_checksum": input_artifact.checksum_sha256,
            },
            "token_count": len(text.split()),
            "character_count": len(text),
            "checksum": _digest(text),
            "embedding": {
                "status": "READY",
                "profile": "local-deterministic-v1",
                "execution_kind": EXECUTION_KIND,
                "dimension": len(vector),
                "checksum": _digest(vector),
            },
            "created_at": _now(),
        }
        self._put("chunk", chunk_id, chunk, run["run_id"])
        run["links"]["chunks"] = "/layer2/chunks"
        return self._artifact(run["run_id"], asset["asset_id"], "CHUNK_SET", chunk)

    def _run_quality(
        self,
        run: dict[str, Any],
        asset: dict[str, Any],
        journey: str,
        input_artifact: ImmutableArtifactReferenceV1,
    ) -> ImmutableArtifactReferenceV1:
        report_id = str(uuid4())
        decision = "FAIL" if journey == "negative" else "REVIEW" if journey == "review" else "PASS"
        report = {
            "report_id": report_id,
            "organization_id": ORGANIZATION_ID,
            "evaluation_id": str(uuid4()),
            "generation": run["generation"],
            "per_dimension_scores": {"completeness": 9800 if decision == "PASS" else 6200},
            "machine_quality_score_bp": 9800 if decision == "PASS" else 6200,
            "adjudicated_quality_score_bp": None,
            "blocking_failures": ["REQUIRED_ARTIFACT_INVALID"] if decision == "FAIL" else [],
            "unresolved_review_requirements": ["SEMANTIC_CONFIDENCE"]
            if decision == "REVIEW"
            else [],
            "decision": decision,
            "gate_reason_codes": [] if decision == "PASS" else [f"LOCAL_{decision}"],
            "evaluation_state": "COMPLETED",
            "report_checksum": _digest([report_id, decision, input_artifact.checksum_sha256]),
            "rule_results_ref": {"id": f"rules-{report_id}", "version": 1},
        }
        self._put("report", report_id, report, run["run_id"])
        run["quality_report_id"] = report_id
        if decision == "FAIL":
            run.update(
                state="FAILED",
                completion_label="QUALITY_GATE_FAILED",
                failure_code="L2-QUALITY-GATE-FAILED",
                next_action="Correct required artifacts and retry the run",
                finished_at=_now(),
                current_modules=[],
            )
        elif decision == "REVIEW":
            self._create_review(run, asset)
            run.update(
                state="WAITING_REVIEW",
                completion_label="WAITING_FOR_HUMAN_REVIEW",
                needs_review=1,
                current_modules=["L2-M08"],
                next_action="Claim and decide the review task",
            )
        else:
            self._publish(run, report)
        return self._artifact(run["run_id"], asset["asset_id"], "QUALITY_REPORT", report)

    def _create_review(self, run: dict[str, Any], asset: dict[str, Any]) -> dict[str, Any]:
        task_id = str(uuid4())
        semantic = self._list("semantic", run["run_id"])[0]
        task = {
            "task_id": task_id,
            "target_id": semantic["semantic_id"],
            "target_version": 1,
            "generation": run["generation"],
            "required_role": "DATA_STEWARD",
            "due_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "version": 1,
            "state": "OPEN",
            "claimant_id": None,
            "lease_id": None,
            "lease_expires_at": None,
            "owner_module": "L2-M06",
            "target_checksum": semantic["checksum"],
            "root_run_id": run["run_id"],
            "cancellation_fence": 0,
            "root_target_id": asset["asset_id"],
        }
        self._put("review", task_id, task, run["run_id"])
        run["links"]["review"] = f"/layer2/reviews/{task_id}"
        return task

    def _publish(self, run: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
        publication_key = _digest([run["run_id"], run["generation"], "final"])
        remembered = self._idempotent("publication", publication_key)
        if remembered is not None:
            run.update(manifest_id=remembered["manifest_id"], state="SUCCEEDED")
            return remembered
        manifest_id = str(uuid4())
        receipt_id = _digest([publication_key, manifest_id])
        manifest = {
            "manifest_id": manifest_id,
            "logical_id": publication_key,
            "version": 1,
            "organization_id": ORGANIZATION_ID,
            "root_run_id": run["run_id"],
            "generation": run["generation"],
            "scope_key": f"local:{run['run_id']}",
            "lifecycle": "PUBLISHED",
            "groups": [
                {"kind": "SEMANTICS", "required": True, "applicable": True, "entries": 1},
                {
                    "kind": "CHUNKS",
                    "required": False,
                    "applicable": bool(self._list("chunk", run["run_id"])),
                    "entries": len(self._list("chunk", run["run_id"])),
                },
            ],
            "omissions": [],
            "receipts": [
                {
                    "receipt_id": receipt_id,
                    "artifact_id": manifest_id,
                    "artifact_version": 1,
                    "environment_kind": EXECUTION_KIND,
                }
            ],
            "quality_report_id": report["report_id"],
            "lineage_root": _digest([run["run_id"], "lineage"]),
            "completeness": "COMPLETE",
            "workflow_snapshot_id": run["run_id"],
            "input_root": _digest([run["run_id"], "input"]),
            "policy_root": _digest([run["policy_id"], run["policy_version"]]),
            "published_head": True,
            "publication_key": publication_key,
        }
        self._put("manifest", manifest_id, manifest, run["run_id"])
        self._put("receipt", receipt_id, manifest["receipts"][0], run["run_id"])
        completion = {
            "event": "FINAL_PUBLICATION_COMPLETED",
            "run_id": run["run_id"],
            "manifest_id": manifest_id,
            "receipt_id": receipt_id,
            "occurred_at": _now(),
        }
        self._put("completion", str(uuid4()), completion, run["run_id"])
        run.update(
            state="SUCCEEDED",
            completion_label="FINAL_PUBLICATION_CONFIRMED",
            manifest_id=manifest_id,
            manifest_version=1,
            current_modules=[],
            needs_review=0,
            finished_at=_now(),
            next_action=None,
        )
        run["links"]["publication"] = f"/layer2/publication?manifest={manifest_id}"
        self._remember("publication", publication_key, manifest)
        return manifest

    def _record_step(
        self,
        run: dict[str, Any],
        asset: dict[str, Any],
        module: str,
        state: str,
        output: ImmutableArtifactReferenceV1,
    ) -> None:
        step_id = str(uuid4())
        artifact = {
            "schema_version": "1.0",
            "artifact_id": str(output.artifact_id),
            "artifact_kind": output.artifact_kind,
            "artifact_version": output.artifact_version,
            "checksum_sha256": output.checksum_sha256,
            "run_id": run["run_id"],
            "manifest_id": run.get("manifest_id") or run["run_id"],
            "manifest_version": 1,
            "asset_id": asset["asset_id"],
            "asset_display_name": asset["display_name"],
            "step_run_id": step_id,
            "module_owner": module,
            "upstream_artifact_ids": [],
            "item_count": 1,
            "created_at": _now(),
        }
        step = {
            "step_run_id": step_id,
            "node_key": f"{module}:{asset['asset_id']}",
            "asset_id": asset["asset_id"],
            "asset_display_name": asset["display_name"],
            "module_owner": module,
            "operation": MODULE_OPERATIONS.get(module, "READ_PUBLISHED_ASSET"),
            "activation_mode": "REQUIRED",
            "pipeline_order": int(module[-2:]),
            "state": state,
            "attempt": 1,
            "output_count": 0 if state in {"CHECKPOINTED", "NON_RETRYABLE_FAILED"} else 1,
            "outputs": [] if state in {"CHECKPOINTED", "NON_RETRYABLE_FAILED"} else [artifact],
            "dependency_node_keys": [],
            "safe_error_code": "L2-QUALITY-GATE-FAILED"
            if state == "NON_RETRYABLE_FAILED"
            else None,
            "safe_error_message": None,
            "started_at": _now(),
            "finished_at": None if state == "CHECKPOINTED" else _now(),
            "duration_seconds": 0.001,
        }
        self._put("step", step_id, step, run["run_id"])
        if step["outputs"]:
            self._put("artifact", artifact["artifact_id"], artifact, run["run_id"])
        asset["step_states"][module] = state
        asset["step_summary"].append({"module": module, "state": state})
        asset["output_count"] += step["output_count"]
        run["step_counts"][state] = run["step_counts"].get(state, 0) + 1
        run["updated_at"] = _now()

    def run(self, run_id: str) -> dict[str, Any]:
        run = self._get("run", run_id)
        if run is None:
            raise KeyError(run_id)
        return run

    def decide_review(
        self, task_id: str, idempotency_key: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        remembered = self._idempotent("decision", idempotency_key)
        if remembered is not None:
            return remembered
        task = self._get("review", task_id)
        if task is None:
            raise KeyError(task_id)
        if body.get("expected_task_version") != task["version"]:
            raise ValueError("STALE_TASK_VERSION")
        if task["state"] != "CLAIMED" or body.get("lease_id") != task["lease_id"]:
            raise ValueError("ACTIVE_LEASE_REQUIRED")
        decision = str(body.get("decision", ""))
        task.update(state="DECIDED", version=task["version"] + 1)
        self._put("review", task_id, task, task["root_run_id"])
        outcome_id = str(uuid4())
        effect = {
            "outcome_id": outcome_id,
            "target_id": task["target_id"],
            "input_binding_hash": _digest([task_id, task["target_checksum"], decision]),
            "state": "APPLIED",
            "failure_code": None,
            "receipt": {
                "receipt_id": _digest([outcome_id, "owner-effect"]),
                "owner_module": task["owner_module"],
                "effect": decision,
            },
        }
        self._put("effect", outcome_id, effect, task["root_run_id"])
        run = self.run(task["root_run_id"])
        if decision in {"APPROVE", "REQUEST_REWORK"}:
            report = self._get("report", run["quality_report_id"])
            if report is None:
                raise RuntimeError("quality report disappeared")
            report.update(
                decision="PASS",
                adjudicated_quality_score_bp=9000,
                unresolved_review_requirements=[],
                gate_reason_codes=[],
            )
            self._put("report", report["report_id"], report, run["run_id"])
            self._publish(run, report)
        else:
            run.update(
                state="FAILED",
                completion_label="REVIEW_REJECTED",
                failure_code="L2-REVIEW-REJECTED",
                next_action="Correct the owner artifact and retry",
                current_modules=[],
                finished_at=_now(),
            )
        self._put("run", run["run_id"], run, run["run_id"])
        response = {
            "task_id": task_id,
            "task_state": task["state"],
            "task_version": task["version"],
            "decision_id": str(uuid4()),
            "decision_state": "COMMITTED",
            "outcome_id": outcome_id,
            "effect_state": effect["state"],
        }
        self._remember("decision", idempotency_key, response)
        return response


def _require_local_token(authorization: str | None) -> None:
    if authorization != f"Bearer {LOCAL_TOKEN}":
        raise HTTPException(status_code=401, detail={"code": "AUTH_REQUIRED"})


def create_local_business_app(runtime: LocalBusinessRuntime) -> FastAPI:
    """Create the local profile API using the same management URL surface."""

    app = FastAPI(title="Data Platform Local Business Runtime")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ready", "profile": "LOCAL_BUSINESS"}

    @app.get("/api/management/v1/layer2/capabilities")
    def capabilities() -> dict[str, Any]:
        return runtime.capabilities()

    @app.get("/api/management/v1/layer2/overview")
    def overview() -> dict[str, Any]:
        runs = runtime._list("run")
        return {
            "total_runs": len(runs),
            "total_attempts": len(runs),
            "running_runs": sum(item["state"] in {"RUNNING", "WAITING_REVIEW"} for item in runs),
            "failed_runs": sum(item["state"] == "FAILED" for item in runs),
            "completed_m01_m05_runs": sum(item["state"] == "SUCCEEDED" for item in runs),
            "processed_assets": len(runtime._list("asset")),
            "normalized_outputs": len(runtime._list("artifact")),
            "entity_outputs": 0,
            "needs_review": sum(item["state"] == "WAITING_REVIEW" for item in runs),
            "quarantined_assets": 0,
            "attention": [],
            "runtime": {f"L2-M{number:02d}": "READY" for number in range(1, 9)},
            "completion_label": "FINAL_PUBLICATION_CONFIRMED",
        }

    @app.post("/api/management/v1/layer2/local-business/journeys/{journey}")
    def journey(
        journey: Literal["automatic", "document", "review", "negative"],
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        return runtime.submit_journey(journey, idempotency_key)

    @app.get("/api/management/v1/layer2/runs")
    def runs() -> dict[str, Any]:
        return {"items": runtime._list("run"), "next_cursor": None}

    @app.get("/api/management/v1/layer2/runs/{run_id}")
    def run(run_id: str) -> dict[str, Any]:
        try:
            return runtime.run(run_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="run not found") from error

    @app.get("/api/management/v1/layer2/runs/{run_id}/{collection}")
    def run_collection(
        run_id: str, collection: Literal["steps", "assets", "outputs"]
    ) -> dict[str, Any]:
        kind = {"steps": "step", "assets": "asset", "outputs": "artifact"}[collection]
        return {"items": runtime._list(kind, run_id), "next_cursor": None}

    @app.get("/api/management/v1/layer2/semantics")
    def semantics(run_id: str = "") -> dict[str, Any]:
        return {"items": runtime._list("semantic", run_id), "next_cursor": None}

    @app.get("/api/management/v1/layer2/semantics/{semantic_id}")
    def semantic(semantic_id: str) -> dict[str, Any]:
        item = runtime._get("semantic", semantic_id)
        if item is None:
            raise HTTPException(status_code=404, detail="semantic not found")
        return item

    @app.get("/api/management/v1/layer2/chunks")
    def chunks(run_id: str = "") -> dict[str, Any]:
        return {"items": runtime._list("chunk", run_id), "next_cursor": None}

    @app.get("/api/management/v1/layer2/chunks/{chunk_id}")
    def chunk(chunk_id: str) -> dict[str, Any]:
        item = runtime._get("chunk", chunk_id)
        if item is None:
            raise HTTPException(status_code=404, detail="chunk not found")
        return item

    @app.get("/api/management/v2/layer2/session")
    def session(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        _require_local_token(authorization)
        return {
            "principal_id": "local-operator",
            "organization_id": ORGANIZATION_ID,
            "roles": ["OPERATOR", "DATA_STEWARD", "REVIEWER"],
            "scopes": ["quality:read", "review:write", "publication:write", "publication:revoke"],
        }

    @app.get("/api/management/v2/layer2/review-tasks")
    def review_tasks(
        organization_id: str,
        authorization: str | None = Header(default=None),
        limit: int = Query(default=50, ge=1, le=100),
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        if organization_id != ORGANIZATION_ID:
            raise HTTPException(status_code=403, detail="organization mismatch")
        return {"items": runtime._list("review")[:limit], "next_cursor": None}

    @app.get("/api/management/v2/layer2/review-tasks/{task_id}")
    def review_task(
        task_id: str, organization_id: str, authorization: str | None = Header(default=None)
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        item = runtime._get("review", task_id)
        if item is None or organization_id != ORGANIZATION_ID:
            raise HTTPException(status_code=404, detail="review task not found")
        return item

    @app.get("/api/management/v2/layer2/review-tasks/{task_id}/evidence-preview")
    def evidence(
        task_id: str, organization_id: str, authorization: str | None = Header(default=None)
    ) -> dict[str, Any]:
        task = review_task(task_id, organization_id, authorization)
        return {
            "task_id": task_id,
            "target_id": task["target_id"],
            "target_version": task["target_version"],
            "generation": task["generation"],
            "preview": {"fact": "synthetic-customer has_status active"},
            "redaction": "RAW_CONTENT_PII_AND_VECTORS_OMITTED",
        }

    @app.post("/api/management/v2/layer2/review-tasks/{task_id}/{operation}")
    async def lease(
        task_id: str,
        operation: str,
        request: Request,
        authorization: str | None = Header(default=None),
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        body = await request.json()
        if operation == "decisions":
            if not idempotency_key:
                raise HTTPException(status_code=422, detail="Idempotency-Key is required")
            try:
                return runtime.decide_review(task_id, idempotency_key, body)
            except KeyError as error:
                raise HTTPException(status_code=404, detail="review task not found") from error
            except ValueError as error:
                raise HTTPException(status_code=409, detail={"code": str(error)}) from error
        if operation not in {"claim", "renew", "release"}:
            raise HTTPException(status_code=404, detail="review operation not found")
        task = runtime._get("review", task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="review task not found")
        if body.get("expected_task_version") != task["version"]:
            raise HTTPException(status_code=409, detail={"code": "STALE_TASK_VERSION"})
        task["version"] += 1
        if operation == "release":
            task.update(state="OPEN", claimant_id=None, lease_id=None, lease_expires_at=None)
        else:
            task.update(
                state="CLAIMED",
                claimant_id="local-operator",
                lease_id=body.get("lease_id"),
                lease_expires_at=(datetime.now(UTC) + timedelta(minutes=15)).isoformat(),
            )
        runtime._put("review", task_id, task, task["root_run_id"])
        return task

    @app.post("/api/management/v2/layer2/review-tasks/{task_id}/decisions")
    async def decision(
        task_id: str,
        request: Request,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        try:
            return runtime.decide_review(task_id, idempotency_key, await request.json())
        except KeyError as error:
            raise HTTPException(status_code=404, detail="review task not found") from error
        except ValueError as error:
            raise HTTPException(status_code=409, detail={"code": str(error)}) from error

    @app.get("/api/management/v2/layer2/review-effects/{outcome_id}")
    def effect(
        outcome_id: str, organization_id: str, authorization: str | None = Header(default=None)
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        item = runtime._get("effect", outcome_id)
        if item is None or organization_id != ORGANIZATION_ID:
            raise HTTPException(status_code=404, detail="effect not found")
        return item

    @app.get("/api/management/v2/layer2/quality-reports/{report_id}")
    def report(
        report_id: str, organization_id: str, authorization: str | None = Header(default=None)
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        item = runtime._get("report", report_id)
        if item is None or organization_id != ORGANIZATION_ID:
            raise HTTPException(status_code=404, detail="report not found")
        return item

    @app.get("/api/management/v2/layer2/manifests/{manifest_id}")
    def manifest(
        manifest_id: str, organization_id: str, authorization: str | None = Header(default=None)
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        item = runtime._get("manifest", manifest_id)
        if item is None or organization_id != ORGANIZATION_ID:
            raise HTTPException(status_code=404, detail="manifest not found")
        return item

    @app.post("/api/management/v2/layer2/publication-intents/{publication_key}/reconcile")
    async def reconcile(
        publication_key: str,
        request: Request,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        remembered = runtime._idempotent("reconcile", idempotency_key)
        if remembered is not None:
            return remembered
        body = await request.json()
        if body.get("organization_id") != ORGANIZATION_ID:
            raise HTTPException(status_code=403, detail="organization mismatch")
        matches = [
            item for item in runtime._list("manifest") if item["logical_id"] == publication_key
        ]
        if not matches:
            raise HTTPException(status_code=404, detail="publication intent not found")
        item = matches[0]
        if body.get("cancelled") or body.get("active_generation") != item["generation"]:
            raise HTTPException(status_code=409, detail={"code": "STALE_OR_CANCELLED_GENERATION"})
        response = {
            "manifest_id": item["manifest_id"],
            "lifecycle": item["lifecycle"],
            "publication_key": publication_key,
            "receipt_count": len(item["receipts"]),
        }
        runtime._remember("reconcile", idempotency_key, response)
        return response

    @app.post("/api/management/v2/layer2/manifests/{manifest_id}/revoke")
    async def revoke(
        manifest_id: str,
        request: Request,
        authorization: str | None = Header(default=None),
        idempotency_key: str = Header(alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        _require_local_token(authorization)
        remembered = runtime._idempotent("revoke", idempotency_key)
        if remembered is not None:
            return remembered
        body = await request.json()
        item = runtime._get("manifest", manifest_id)
        if item is None or body.get("organization_id") != ORGANIZATION_ID:
            raise HTTPException(status_code=404, detail="manifest not found")
        if body.get("expected_manifest_version") != item["version"]:
            raise HTTPException(status_code=409, detail={"code": "STALE_MANIFEST_VERSION"})
        item.update(
            lifecycle="REVOKED",
            published_head=False,
            version=item["version"] + 1,
            revocation={
                "reason_code": body.get("reason_code"),
                "incident_ref": body.get("incident_ref"),
                "revoked_at": _now(),
            },
        )
        runtime._put("manifest", manifest_id, item, item["root_run_id"])
        response = {
            "manifest_id": manifest_id,
            "lifecycle": "REVOKED",
            "version": item["version"],
            "published_head": False,
        }
        runtime._remember("revoke", idempotency_key, response)
        return response

    return app


__all__ = ["EXECUTION_KIND", "LOCAL_TOKEN", "LocalBusinessRuntime", "create_local_business_app"]
