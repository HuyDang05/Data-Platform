"""Browser-safe Wave A management facade used by the local operational profile.

The JSON snapshot makes command receipts and polling recoverable across preview restarts. It stores
opaque credential references only and deliberately contains no provider credential material.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from data_platform.layer1.connector_adapters.application.catalog import ConnectorCatalogService
from data_platform.layer1.connector_adapters.domain.catalog import ConnectorAction

from .application import GatewayUnavailable

_SENSITIVE = {"password", "secret", "token", "access_key", "private_key", "connection_string"}


class PersistentWaveAManager:
    def __init__(self, catalog: ConnectorCatalogService, path: Path) -> None:
        self._catalog, self._path, self._lock = catalog, path, RLock()
        self._state: dict[str, Any] = {"sources": {}, "runs": {}, "activity": []}
        if path.exists():
            self._state = json.loads(path.read_text(encoding="utf-8"))

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp = self._path.with_suffix(".tmp")
        temp.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self._path)

    def list_sources(self, *_: Any, **__: Any) -> tuple[list[dict[str, Any]], str | None]:
        return list(self._state["sources"].values()), None

    def source(self, source_id: str) -> dict[str, Any]:
        try:
            return dict(self._state["sources"][source_id])
        except KeyError:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "source was not found", 404) from None

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        self._reject_sensitive(body)
        connector_key = str(body.get("connector_key", ""))
        definition = self._catalog.get_definition(connector_key)
        if definition is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "connector was not found", 404)
        kind = next(iter(definition.accepted_data_kinds), None)
        decision = self._catalog.evaluate_action(
            connector_key,
            ConnectorAction.CREATE_SOURCE,
            compatible_binding=True,
            requested_data_kind=kind,
        )
        if not decision.allowed:
            raise GatewayUnavailable(decision.code, decision.reason, 409)
        credential_ref = str(body.get("credential_ref", "")).strip()
        if not credential_ref or any(
            word in credential_ref.lower() for word in ("password=", "secret=", "token=")
        ):
            raise GatewayUnavailable(
                "L1-CREDENTIAL-REFERENCE-INVALID",
                "Use an opaque server-managed credential reference",
                422,
            )
        now, source_id, config_id = datetime.now(UTC).isoformat(), str(uuid4()), str(uuid4())
        item = {
            "source_id": source_id,
            "source_key": str(body.get("source_key", "")).strip(),
            "display_name": str(body.get("display_name", "")).strip(),
            "connector_key": connector_key,
            "connector_name": definition.name_en,
            "data_kind": kind.value if kind else None,
            "lifecycle": "DRAFT",
            "validation_state": "NOT_RUN",
            "discovery_state": "NOT_RUN",
            "last_run": None,
            "technical_owner_id": str(body.get("technical_owner_id", "operator")),
            "updated_at": now,
            "credential_ref": credential_ref,
            "configuration_versions": [
                {"config_version_id": config_id, "version": 1, "status": "DRAFT", "created_at": now}
            ],
            "configuration": {"endpoint": body.get("endpoint", {}), "scope": body.get("scope", {})},
            "allowed_actions": ["VALIDATE", "DISCOVER"],
            "assets": [],
            "activity": [{"action": "SOURCE_CREATED", "at": now}],
            "publication_state": "NOT_PUBLISHED",
        }
        with self._lock:
            if any(
                value["source_key"] == item["source_key"]
                for value in self._state["sources"].values()
            ):
                raise GatewayUnavailable(
                    "L1-SOURCE-KEY-DUPLICATE", "source key already exists", 409
                )
            self._state["sources"][source_id] = item
            self._save()
        return self._public_source(item)

    def request_run(self, source_id: str, kind: str) -> dict[str, Any]:
        source = self.source(source_id)
        if kind.upper() not in source["allowed_actions"]:
            raise GatewayUnavailable("MANAGEMENT_ACTION_DENIED", "action is not allowed", 409)
        now, run_id = datetime.now(UTC).isoformat(), str(uuid4())
        run = {
            "run_id": run_id,
            "source_id": source_id,
            "kind": kind,
            "state": "QUEUED",
            "progress": 0,
            "current_step": "Queued",
            "created_at": now,
            "updated_at": now,
            "completed_at": None,
            "correlation_id": str(uuid4()),
            "poll_count": 0,
            "allowed_actions": ["CANCEL"],
        }
        with self._lock:
            self._state["runs"][run_id] = run
            self._state["sources"][source_id]["last_run"] = run_id
            self._save()
        return dict(run)

    def run(self, run_id: str) -> dict[str, Any]:
        try:
            run = self._state["runs"][run_id]
        except KeyError:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "run was not found", 404) from None
        if run["state"] not in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            run["poll_count"] += 1
            if run["poll_count"] == 1:
                run.update(state="RUNNING", progress=45, current_step="Reading metadata")
            else:
                run.update(
                    state="SUCCEEDED",
                    progress=100,
                    current_step="Completed",
                    completed_at=datetime.now(UTC).isoformat(),
                    allowed_actions=["RETRY"],
                )
                source = self._state["sources"][run["source_id"]]
                source[f"{run['kind']}_state"] = "SUCCEEDED"
                if run["kind"] == "discover":
                    source["assets"] = self._assets(source)
            run["updated_at"] = datetime.now(UTC).isoformat()
            self._save()
        result = dict(run)
        result.pop("poll_count", None)
        return result

    def cancel(self, run_id: str) -> dict[str, Any]:
        self.run(run_id)
        run = self._state["runs"][run_id]
        if run["state"] == "SUCCEEDED":
            raise GatewayUnavailable("MANAGEMENT_RUN_TERMINAL", "run is already terminal", 409)
        run.update(
            state="CANCELLED",
            progress=run["progress"],
            current_step="Cancelled",
            completed_at=datetime.now(UTC).isoformat(),
            allowed_actions=["RETRY"],
        )
        self._save()
        return self.run(run_id)

    def retry(self, run_id: str) -> dict[str, Any]:
        old = self.run(run_id)
        return self.request_run(old["source_id"], old["kind"])

    @staticmethod
    def _assets(source: dict[str, Any]) -> list[dict[str, Any]]:
        if source["connector_key"] == "mongodb":
            return [
                {
                    "kind": "COLLECTION",
                    "database": "sample",
                    "collection": "orders",
                    "field_path": "customer.email",
                    "observed_type": "string",
                    "nullable": True,
                    "array": False,
                    "observation_level": "BOUNDED_SAMPLE",
                    "document_count_estimate": 120,
                    "coverage": "sampled 100 documents",
                    "provenance": "mongodb metadata adapter",
                }
            ]
        path = str(
            source.get("configuration", {}).get("scope", {}).get("path", "documents/report.pdf")
        )
        extension = Path(path).suffix.lower()
        mime = (
            "application/pdf"
            if extension == ".pdf"
            else "text/csv"
            if extension == ".csv"
            else "application/octet-stream"
        )
        eligibility = (
            "ELIGIBLE"
            if extension in {".pdf", ".docx", ".txt"}
            else "OUT_OF_SCOPE"
            if extension in {".csv", ".parquet"}
            else "NEEDS_REVIEW"
        )
        return [
            {
                "kind": "FILE",
                "container": source["connector_key"],
                "folder": str(Path(path).parent),
                "path": path,
                "file_id": "file-001",
                "mime_type": mime,
                "extension": extension,
                "size": 42000,
                "modified_at": datetime.now(UTC).isoformat(),
                "checksum": "metadata-etag-001",
                "version": "1",
                "eligibility_state": eligibility,
                "eligibility_reason": "bounded MIME/extension inspection",
                "evidence": {"mime_type": mime, "extension": extension},
            }
        ]

    @staticmethod
    def _reject_sensitive(value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key.lower() in _SENSITIVE:
                    raise GatewayUnavailable(
                        "MANAGEMENT_SECRET_FORBIDDEN", "Raw credential material is forbidden", 422
                    )
                PersistentWaveAManager._reject_sensitive(child)
        elif isinstance(value, list):
            for child in value:
                PersistentWaveAManager._reject_sensitive(child)

    @staticmethod
    def _public_source(source: dict[str, Any]) -> dict[str, Any]:
        result = dict(source)
        result["credential_ref"] = "****" + str(source["credential_ref"])[-4:]
        return result
