"""Browser-safe Wave A management facade used by the local operational profile.

The JSON snapshot makes command receipts and polling recoverable across preview restarts. It stores
opaque credential references only and deliberately contains no provider credential material.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any, cast
from uuid import uuid4

from data_platform.layer1_integration.m02_connector_adapters.application.catalog import (
    ConnectorCatalogService,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.catalog import ConnectorAction
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)

_SENSITIVE = {"password", "secret", "token", "access_key", "private_key", "connection_string"}


class PersistentWaveAManager:
    def __init__(self, catalog: ConnectorCatalogService, path: Path) -> None:
        self._catalog, self._path, self._lock = catalog, path, RLock()
        self._state: dict[str, Any] = {
            "sources": {},
            "runs": {},
            "candidates": {},
            "manifests": {},
            "handoffs": {},
            "audit": [],
            "receipts": {},
        }
        if path.exists():
            self._state = json.loads(path.read_text(encoding="utf-8"))
            for key, default in (
                ("candidates", {}),
                ("manifests", {}),
                ("handoffs", {}),
                ("audit", []),
                ("receipts", {}),
            ):
                self._state.setdefault(key, default)

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp = self._path.with_suffix(".tmp")
        temp.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self._path)

    def list_sources(self, *_: Any, **__: Any) -> tuple[list[dict[str, Any]], str | None]:
        organization_id = str(_[0]) if _ else ""
        page_size = int(_[3]) if len(_) > 3 else 50
        cursor = str(_[4]) if len(_) > 4 and _[4] else None
        values = [
            source
            for source in self._state["sources"].values()
            if not organization_id or source.get("organization_id") == organization_id
        ]
        start = (
            0
            if cursor is None
            else next(
                (
                    index + 1
                    for index, source in enumerate(values)
                    if source.get("source_id") == cursor
                ),
                len(values),
            )
        )
        selected = values[start : start + page_size]
        next_cursor = (
            str(selected[-1]["source_id"]) if selected and start + page_size < len(values) else None
        )
        return [self._source_list_projection(source) for source in selected], next_cursor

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
            "organization_id": str(body.get("organization_id", "thesis-org")),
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
            "business_owner_id": str(body.get("business_owner_id", "")).strip(),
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
            self._audit(
                "SOURCE_CREATED",
                source_id,
                str(body.get("requested_by", "operator")),
                "COMMITTED",
                "source registered",
            )
            self._save()
        return self._public_source(item)

    def request_run(
        self, source_id: str, kind: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        del context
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
                state_key = "validation_state" if run["kind"] == "validate" else "discovery_state"
                source[state_key] = "SUCCEEDED"
                if run["kind"] == "discover":
                    source["assets"] = self._assets(source)
                    self._create_candidate(source, run)
                self._audit(
                    f"{run['kind'].upper()}_SUCCEEDED",
                    run_id,
                    "worker",
                    "SUCCEEDED",
                    "metadata-only operation completed",
                    run["correlation_id"],
                )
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

    def list_runs(self) -> tuple[list[dict[str, Any]], str | None]:
        values = [self._public_run(item) for item in self._state["runs"].values()]
        return sorted(values, key=lambda item: item["created_at"], reverse=True), None

    def list_assets(self) -> tuple[list[dict[str, Any]], str | None]:
        values: list[dict[str, Any]] = []
        for source in self._state["sources"].values():
            values.extend(
                dict(asset)
                for asset in source.get("assets", [])
                if isinstance(asset, dict) and asset.get("asset_id")
            )
        return values, None

    def asset(self, asset_id: str) -> dict[str, Any]:
        for item in self.list_assets()[0]:
            if item["asset_id"] == asset_id:
                return item
        raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "asset was not found", 404)

    def list_candidates(
        self,
        organization_id: str = "",
        cursor: str | None = None,
        page_size: int = 50,
    ) -> tuple[list[dict[str, Any]], str | None]:
        values = sorted(
            (
                item
                for item in self._state["candidates"].values()
                if not organization_id
                or self._state["sources"].get(str(item.get("source_id")), {}).get("organization_id")
                == organization_id
            ),
            key=lambda item: item["created_at"],
            reverse=True,
        )
        start = (
            0
            if cursor is None
            else next(
                (
                    index + 1
                    for index, item in enumerate(values)
                    if item.get("candidate_id") == cursor
                ),
                len(values),
            )
        )
        selected = values[start : start + page_size]
        next_cursor = (
            str(selected[-1]["candidate_id"])
            if selected and start + page_size < len(values)
            else None
        )
        return [self._candidate_list_projection(item) for item in selected], next_cursor

    def candidate(self, candidate_id: str) -> dict[str, Any]:
        try:
            return dict(self._state["candidates"][candidate_id])
        except KeyError:
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "candidate was not found", 404
            ) from None

    def review_asset(
        self,
        candidate_id: str,
        asset_id: str,
        *,
        decision: str,
        actor: str,
        reason: str,
        expected_version: int = -1,
        organization_id: str = "",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        del expected_version, organization_id, correlation_id
        candidate = self._candidate_for_action(candidate_id)
        if decision not in {"ELIGIBLE", "OUT_OF_SCOPE"} or not reason.strip():
            raise GatewayUnavailable(
                "MANAGEMENT_REVIEW_INVALID", "decision and reason are required", 422
            )
        asset = next((item for item in candidate["assets"] if item["asset_id"] == asset_id), None)
        if asset is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "candidate asset was not found", 404)
        if asset["eligibility_state"] != "NEEDS_REVIEW":
            raise GatewayUnavailable(
                "MANAGEMENT_REVIEW_CONFLICT", "only NEEDS_REVIEW assets may be reviewed", 409
            )
        now = datetime.now(UTC).isoformat()
        asset.update(
            eligibility_state=decision,
            eligibility_reason=reason,
            review={
                "actor": actor,
                "timestamp": now,
                "reason": reason,
                "audit_evidence": str(uuid4()),
            },
        )
        candidate["decision_version"] = int(candidate.get("decision_version", 0)) + 1
        if not any(item["eligibility_state"] == "NEEDS_REVIEW" for item in candidate["assets"]):
            candidate["allowed_actions"] = ["APPROVE", "REJECT", "REQUEST_CHANGES"]
        self._audit("ASSET_REVIEWED", asset_id, actor, "COMMITTED", reason)
        self._save()
        return dict(candidate)

    def decide_candidate(
        self,
        candidate_id: str,
        *,
        action: str,
        actor: str,
        reason: str,
        expected_version: int = -1,
        organization_id: str = "",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        del expected_version, organization_id, correlation_id
        candidate = self._candidate_for_action(candidate_id)
        if not reason.strip() or action not in {"APPROVE", "REJECT", "REQUEST_CHANGES"}:
            raise GatewayUnavailable(
                "MANAGEMENT_APPROVAL_INVALID", "action and reason are required", 422
            )
        if action == "APPROVE" and any(
            item["eligibility_state"] == "NEEDS_REVIEW" for item in candidate["assets"]
        ):
            raise GatewayUnavailable(
                "M03-ELIGIBILITY-REVIEW-REQUIRED", "all NEEDS_REVIEW assets must be resolved", 409
            )
        state = {
            "APPROVE": "APPROVED",
            "REJECT": "REJECTED",
            "REQUEST_CHANGES": "NEEDS_CHANGES",
        }[action]
        now = datetime.now(UTC).isoformat()
        candidate.update(state=state, decision={"actor": actor, "timestamp": now, "reason": reason})
        candidate["decision_version"] = int(candidate.get("decision_version", 0)) + 1
        candidate["allowed_actions"] = ["PUBLISH"] if state == "APPROVED" else []
        self._audit(f"CANDIDATE_{state}", candidate_id, actor, "COMMITTED", reason)
        self._save()
        return dict(candidate)

    def publish(
        self,
        candidate_id: str,
        *,
        actor: str,
        reason: str,
        expected_version: int,
        idempotency_key: str,
        organization_id: str = "",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        del organization_id, correlation_id
        receipt_key = f"publish:{idempotency_key}"
        if receipt_key in self._state["receipts"]:
            return {**self._state["receipts"][receipt_key], "replayed": True}
        candidate = self.candidate(candidate_id)
        source = self.source(candidate["source_id"])
        if candidate["state"] != "APPROVED":
            raise GatewayUnavailable(
                "M03-CANDIDATE-NOT-APPROVED", "candidate approval is required", 409
            )
        if source["validation_state"] != "SUCCEEDED" or source["discovery_state"] != "SUCCEEDED":
            raise GatewayUnavailable(
                "M03-PUBLICATION-GATE-FAILED",
                "successful validation and discovery are required",
                409,
            )
        history = self._state["manifests"].setdefault(candidate["source_id"], [])
        current_version = len(history)
        if (
            expected_version != current_version
            or expected_version != candidate["expected_manifest_version"]
        ):
            raise GatewayUnavailable("M03-STALE-CANDIDATE", "manifest version has changed", 409)
        eligible = [item for item in candidate["assets"] if item["eligibility_state"] == "ELIGIBLE"]
        if any(item["eligibility_state"] == "NEEDS_REVIEW" for item in candidate["assets"]):
            raise GatewayUnavailable(
                "M03-ELIGIBILITY-REVIEW-REQUIRED", "candidate contains NEEDS_REVIEW assets", 409
            )
        if not eligible:
            raise GatewayUnavailable(
                "M03-NO-ELIGIBLE-ASSETS", "candidate has no eligible assets", 409
            )
        now, manifest_id, reference_id = datetime.now(UTC).isoformat(), str(uuid4()), str(uuid4())
        version = current_version + 1
        integrity = hashlib.sha256(
            json.dumps(eligible, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        manifest = {
            "manifest_id": manifest_id,
            "manifest_version": version,
            "source_id": candidate["source_id"],
            "config_version_id": candidate["config_version_id"],
            "candidate_id": candidate_id,
            "connector_key": source["connector_key"],
            "adapter_pin": {
                "key": source["connector_key"],
                "version": "1.0.0",
                "checksum": "e" * 64,
            },
            "accepted_data_kind": source["data_kind"],
            "eligible_assets": eligible,
            "read_reference": {"reference_id": reference_id, "audience": "layer2-ingestion"},
            "provenance": {
                "run_id": candidate["run_id"],
                "source_id": candidate["source_id"],
                "config_version_id": candidate["config_version_id"],
            },
            "published_at": now,
            "contract_version": "1.0",
            "integrity_checksum": integrity,
            "status": "CURRENT",
        }
        for previous in history:
            previous["status"] = "SUPERSEDED"
        history.append(manifest)
        handoff = {
            "handoff_id": str(uuid4()),
            "manifest_identity": manifest_id,
            "manifest_version": version,
            "source_reference": candidate["source_id"],
            "config_reference": candidate["config_version_id"],
            "connector_adapter_pin": manifest["adapter_pin"],
            "accepted_data_kind": source["data_kind"],
            "eligible_asset_references": [item["asset_id"] for item in eligible],
            "read_reference": manifest["read_reference"],
            "provenance": manifest["provenance"],
            "publication_timestamp": now,
            "contract_version": "1.0",
            "integrity_checksum": integrity,
            "delivery_state": "DELIVERED_TO_STUB",
        }
        self._state["handoffs"][manifest_id] = handoff
        self._state["candidates"][candidate_id]["state"] = "PUBLISHED"
        self._state["candidates"][candidate_id]["allowed_actions"] = []
        receipt = {
            "receipt_id": str(uuid4()),
            "candidate_id": candidate_id,
            "manifest_id": manifest_id,
            "manifest_version": version,
            "handoff": handoff,
            "published_at": now,
            "replayed": False,
        }
        self._state["receipts"][receipt_key] = receipt
        self._audit("MANIFEST_PUBLISHED", manifest_id, actor, "COMMITTED", reason)
        self._save()
        return receipt

    def manifests(self, source_id: str) -> tuple[list[dict[str, Any]], str | None]:
        return list(reversed(self._state["manifests"].get(source_id, []))), None

    def handoff(self, manifest_id: str) -> dict[str, Any]:
        try:
            return dict(self._state["handoffs"][manifest_id])
        except KeyError:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "handoff was not found", 404) from None

    def audit(self) -> tuple[list[dict[str, Any]], str | None]:
        return list(reversed(self._state["audit"])), None

    def list_audit(self) -> tuple[list[dict[str, Any]], str | None]:
        return self.audit()

    def _create_candidate(self, source: dict[str, Any], run: dict[str, Any]) -> None:
        candidate_id = str(uuid4())
        config_id = source["configuration_versions"][-1]["config_version_id"]
        created_at = datetime.now(UTC).isoformat()
        raw_assets = [
            item.get("technical_metadata", item) if isinstance(item, dict) else item
            for item in source["assets"]
        ]
        assets = [
            self._asset_projection(source, item, index, candidate_id, created_at)
            for index, item in enumerate(raw_assets)
        ]
        source["assets"] = assets
        current_version = len(self._state["manifests"].get(source["source_id"], []))
        self._state["candidates"][candidate_id] = {
            "candidate_id": candidate_id,
            "source_id": source["source_id"],
            "config_version_id": config_id,
            "run_id": run["run_id"],
            "state": "PENDING_APPROVAL",
            "change_status": "ADDED" if current_version == 0 else "CHANGED",
            "expected_manifest_version": current_version,
            "decision_version": 0,
            "allowed_actions": (
                ["REVIEW_ASSET", "REJECT", "REQUEST_CHANGES"]
                if any(item["eligibility_state"] == "NEEDS_REVIEW" for item in assets)
                else ["APPROVE", "REJECT", "REQUEST_CHANGES"]
            ),
            "data_kind": source["data_kind"],
            "warnings": ["Human review required"]
            if any(item["eligibility_state"] == "NEEDS_REVIEW" for item in assets)
            else [],
            "assets": assets,
            "diff": {"added": len(assets), "changed": 0, "removed": 0},
            "publication_gate": "BLOCKED_REVIEW"
            if any(item["eligibility_state"] == "NEEDS_REVIEW" for item in assets)
            else "READY_FOR_APPROVAL",
            "created_at": created_at,
        }
        source["candidate_id"] = candidate_id

    def _candidate_for_action(self, candidate_id: str) -> dict[str, Any]:
        try:
            candidate = self._state["candidates"][candidate_id]
        except KeyError:
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "candidate was not found", 404
            ) from None
        if candidate["state"] in {"PUBLISHED", "REJECTED"}:
            raise GatewayUnavailable("M03-CANDIDATE-TERMINAL", "candidate is terminal", 409)
        return cast(dict[str, Any], candidate)

    def _asset_projection(
        self,
        source: dict[str, Any],
        asset: dict[str, Any],
        position: int,
        candidate_id: str,
        created_at: str,
    ) -> dict[str, Any]:
        asset_id = hashlib.sha256(f"{source['source_id']}:{position}".encode()).hexdigest()[:24]
        fact_origin = (
            "DISCOVERED" if asset.get("observation_level") != "BOUNDED_SAMPLE" else "INFERRED"
        )
        kind = str(asset.get("kind") or "FILE")
        identity = (
            f"{asset.get('database')}.{asset.get('collection')}"
            if kind == "COLLECTION"
            else f"gdrive://{asset.get('drive_id', 'my-drive')}/{asset.get('file_id', asset_id)}"
        )
        parent = (
            str(asset.get("database"))
            if kind == "COLLECTION"
            else f"gdrive://{asset.get('drive_id', 'my-drive')}/{asset.get('parent_id', 'root')}"
        )
        checksum = hashlib.sha256(
            json.dumps(asset, sort_keys=True, default=str).encode()
        ).hexdigest()
        return {
            "asset_id": asset_id,
            "source_id": source["source_id"],
            "config_version_id": source["configuration_versions"][-1]["config_version_id"],
            "run_id": source.get("last_run"),
            "connector_key": source["connector_key"],
            "kind": kind,
            "identity": identity,
            "parent": parent,
            "hierarchy": self._hierarchy(source, asset),
            "technical_metadata": asset,
            "eligibility_state": asset.get("eligibility_state", "ELIGIBLE"),
            "eligibility_reason": asset.get(
                "eligibility_reason", "NoSQL collection is in thesis scope"
            ),
            "provenance": {
                "provider_identity": identity,
                "source_id": source["source_id"],
                "config_version_id": source["configuration_versions"][-1]["config_version_id"],
                "discovery_run_id": source.get("last_run"),
                "connector_key": source["connector_key"],
                "policy_version": "asset-eligibility-v1",
            },
            "publishable_asset": asset.get("eligibility_state", "ELIGIBLE") == "ELIGIBLE",
            "candidate_id": candidate_id,
            "candidate_checksum": checksum,
            "candidate_version": "INITIAL",
            "candidate_created_at": created_at,
            "policy_version": "asset-eligibility-v1",
            "last_observed_at": source["updated_at"],
            "confidence": "MEDIUM" if fact_origin == "INFERRED" else "HIGH",
            "evidence": asset.get(
                "evidence", {"observation_level": asset.get("observation_level", "DECLARED")}
            ),
            "warnings": ["Observed sample is not an absolute schema"]
            if fact_origin == "INFERRED"
            else [],
            "change_status": "ADDED",
            "fact_origin": fact_origin,
        }

    @staticmethod
    def _hierarchy(source: dict[str, Any], asset: dict[str, Any]) -> list[dict[str, str]]:
        del source
        if asset.get("kind") == "COLLECTION":
            database = str(asset.get("database", "unknown"))
            collection = str(asset.get("collection", "unknown"))
            return [
                {"kind": "DATABASE", "identity": database},
                {"kind": "COLLECTION", "identity": f"{database}.{collection}"},
            ]
        drive_id = str(asset.get("drive_id", "my-drive"))
        file_id = str(asset.get("file_id", "unknown"))
        parent_id = str(asset.get("parent_id", "root"))
        values = [
            {"kind": "DRIVE", "identity": f"gdrive://{drive_id}"},
            {"kind": "ROOT", "identity": f"gdrive://{drive_id}/root"},
        ]
        if asset.get("kind") != "FOLDER":
            values.append({"kind": "FOLDER", "identity": f"gdrive://{drive_id}/{parent_id}"})
        values.append(
            {"kind": str(asset.get("kind", "FILE")), "identity": f"gdrive://{drive_id}/{file_id}"}
        )
        return values

    @staticmethod
    def _public_run(run: dict[str, Any]) -> dict[str, Any]:
        result = dict(run)
        result.pop("poll_count", None)
        result["run_type"] = result["kind"].upper()
        result["retry_count"] = max(0, result.get("attempt", 1) - 1)
        result["step_history"] = [
            {"step": "QUEUED", "at": result["created_at"]},
            {"step": result["current_step"], "at": result["updated_at"]},
        ]
        result["error_code"] = result.get("error_code")
        return result

    def _audit(
        self,
        action: str,
        resource: str,
        actor: str,
        outcome: str,
        reason: str,
        correlation_id: str | None = None,
    ) -> None:
        self._state["audit"].append(
            {
                "audit_id": str(uuid4()),
                "actor": actor,
                "action": action,
                "resource": resource,
                "timestamp": datetime.now(UTC).isoformat(),
                "correlation_id": correlation_id or str(uuid4()),
                "outcome": outcome,
                "reason": reason,
            }
        )

    @staticmethod
    def _assets(source: dict[str, Any]) -> list[dict[str, Any]]:
        if source["connector_key"] == "mongodb":
            return [
                {
                    "kind": "COLLECTION",
                    "database": "sample",
                    "collection": "orders",
                    "observed_schema": {"required": ["order_id"]},
                    "observation_level": "DECLARED_VALIDATOR",
                    "document_count_estimate": 120,
                    "eligibility_state": "ELIGIBLE",
                    "eligibility_reason": "MONGODB_COLLECTION_HANDOFF_READY",
                }
            ]
        if source["connector_key"] == "s3-compatible":
            mime = str(
                source.get("configuration", {}).get("scope", {}).get("mime_type", "application/pdf")
            )
            eligible = mime in {
                "application/pdf",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "text/plain",
            }
            return [
                {
                    "kind": "FILE",
                    "drive_id": "s3-compatible",
                    "parent_id": "root",
                    "file_id": "object-1",
                    "name": "report.pdf",
                    "path": "documents/report.pdf",
                    "mime_type": mime,
                    "modified_at": datetime.now(UTC).isoformat(),
                    "eligibility_state": "ELIGIBLE" if eligible else "OUT_OF_SCOPE",
                    "eligibility_reason": (
                        "MIME_ALLOWED_FOR_LAYER2_HANDOFF"
                        if eligible
                        else "STRUCTURED_OR_DUMP_DATA_OUT_OF_SCOPE"
                    ),
                }
            ]
        common = {
            "drive_id": "my-drive",
            "parent_id": "root",
            "folder": "documents",
            "modified_at": datetime.now(UTC).isoformat(),
        }
        return [
            {
                **common,
                "kind": "FOLDER",
                "file_id": "folder-1",
                "name": "documents",
                "path": "root/documents",
                "mime_type": "application/vnd.google-apps.folder",
                "eligibility_state": "OUT_OF_SCOPE",
                "eligibility_reason": "CONTAINER_NODE_NOT_PUBLISHABLE",
            },
            {
                **common,
                "parent_id": "folder-1",
                "kind": "FILE",
                "file_id": "file-pdf",
                "name": "report.pdf",
                "path": "root/documents/report.pdf",
                "mime_type": "application/pdf",
                "eligibility_state": "ELIGIBLE",
                "eligibility_reason": "MIME_ALLOWED_FOR_LAYER2_HANDOFF",
            },
            {
                **common,
                "parent_id": "folder-1",
                "kind": "FILE",
                "file_id": "file-unknown",
                "name": "unknown",
                "path": "root/documents/unknown",
                "mime_type": "application/x-unknown",
                "eligibility_state": "NEEDS_REVIEW",
                "eligibility_reason": "MIME_TYPE_UNRECOGNIZED",
            },
            {
                **common,
                "parent_id": "folder-1",
                "kind": "FILE",
                "file_id": "file-image",
                "name": "diagram.png",
                "path": "root/documents/diagram.png",
                "mime_type": "image/png",
                "eligibility_state": "OUT_OF_SCOPE",
                "eligibility_reason": "IMAGE_REQUIRES_LAYER2_OCR_CONTRACT",
            },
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

    @staticmethod
    def _source_list_projection(source: dict[str, Any]) -> dict[str, Any]:
        return {
            key: source.get(key)
            for key in (
                "source_id",
                "source_key",
                "display_name",
                "connector_key",
                "connector_name",
                "lifecycle",
                "validation_state",
                "discovery_state",
                "last_run",
                "technical_owner_id",
                "business_owner_id",
                "updated_at",
                "allowed_actions",
                "publication_state",
            )
        }

    @staticmethod
    def _candidate_list_projection(candidate: dict[str, Any]) -> dict[str, Any]:
        return {
            key: candidate.get(key)
            for key in (
                "candidate_id",
                "source_id",
                "config_version_id",
                "run_id",
                "state",
                "change_status",
                "expected_manifest_version",
                "decision_version",
                "publication_gate",
                "created_at",
            )
        }
