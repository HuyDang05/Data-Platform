"""Gateway queries over versioned public module contracts."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict
from datetime import datetime
from inspect import signature
from typing import Any, NoReturn, Protocol, cast
from uuid import UUID

from data_platform.layer1_integration.m02_connector_adapters.application.catalog import (
    ConnectorCatalogService,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    HeadReadRequestV1,
    ResyncCommandV1,
    StatusQueryV1,
)
from data_platform.layer5_management.m01_management_gateway.catalog.lineage_trace import (
    trace_lineage,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Layer3ResyncAccepted,
    Layer3ResyncRequest,
    Layer3StatusView,
    LineageTraceRequest,
)
from data_platform.layer5_management.m01_management_gateway.common.domain import sanitize_projection


def _optional_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized or None


class GatewayUnavailable(RuntimeError):
    def __init__(self, code: str, detail: str, status_code: int = 503) -> None:
        super().__init__(detail)
        self.code, self.detail, self.status_code = code, detail, status_code


class SourceReader(Protocol):
    def list_sources(
        self,
        organization_id: str,
        principal_id: str,
        roles: frozenset[str],
        page_size: int,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]: ...

    def source(self, source_id: str, organization_id: str = "") -> dict[str, Any]: ...
    def dashboard_summary(self, organization_id: str) -> dict[str, Any]: ...
    def create_source(self, body: dict[str, Any]) -> dict[str, Any]: ...
    def request_run(self, source_id: str, kind: str, context: dict[str, Any]) -> dict[str, Any]: ...
    def run(self, run_id: str, organization_id: str = "") -> dict[str, Any]: ...
    def cancel(self, run_id: str, organization_id: str = "") -> dict[str, Any]: ...
    def retry(self, run_id: str, organization_id: str = "") -> dict[str, Any]: ...
    def list_runs(self, organization_id: str = "") -> tuple[list[dict[str, Any]], str | None]: ...
    def list_assets(self) -> tuple[list[dict[str, Any]], str | None]: ...
    def asset(self, asset_id: str) -> dict[str, Any]: ...
    def list_candidates(
        self,
        organization_id: str = "",
        cursor: str | None = None,
        page_size: int = 50,
    ) -> tuple[list[dict[str, Any]], str | None]: ...
    def candidate(self, candidate_id: str) -> dict[str, Any]: ...
    def review_asset(
        self, candidate_id: str, asset_id: str, *, decision: str, actor: str, reason: str
    ) -> dict[str, Any]: ...
    def decide_candidate(
        self, candidate_id: str, *, action: str, actor: str, reason: str
    ) -> dict[str, Any]: ...
    def publish(
        self,
        candidate_id: str,
        *,
        actor: str,
        reason: str,
        expected_version: int,
        idempotency_key: str,
    ) -> dict[str, Any]: ...
    def manifests(self, source_id: str) -> tuple[list[dict[str, Any]], str | None]: ...
    def handoff(self, manifest_id: str) -> dict[str, Any]: ...
    def publication_event(self, manifest_id: str, organization_id: str) -> bytes: ...
    def audit(self) -> tuple[list[dict[str, Any]], str | None]: ...


class CredentialReceipt(Protocol):
    reference_id: UUID
    credential_type: str
    masked_identifier: str
    created_at: datetime


class CredentialVault(Protocol):
    def store_username_password(
        self,
        *,
        organization_id: str,
        username: str,
        password: str,
        auth_source: str,
        actor: str,
    ) -> CredentialReceipt: ...

    def store_service_account(
        self,
        *,
        organization_id: str,
        service_account_json: str,
        actor: str,
    ) -> CredentialReceipt: ...

    def revoke(
        self, reference_id: UUID, organization_id: str, *, actor: str, reason: str
    ) -> None: ...


class GatewayService:
    def __init__(
        self,
        catalog: ConnectorCatalogService,
        source_reader: SourceReader | None = None,
        credential_vault: CredentialVault | None = None,
    ) -> None:
        self._catalog = catalog
        self._source_reader = source_reader
        self._credential_vault = credential_vault

    def _reader_method(self, name: str, capability: str) -> Callable[..., Any]:
        reader = self._source_reader
        if reader is None:
            self.unavailable(capability)
        method = getattr(reader, name, None)
        if not callable(method):
            self.unavailable(capability)
        return cast(Callable[..., Any], method)

    def dashboard(self, organization_id: str = "") -> dict[str, Any]:
        definitions = self._catalog.list_definitions()
        result: dict[str, Any] = {
            "connector_count": len(definitions),
            "available_connector_count": sum(
                item.runtime_status.value == "AVAILABLE" for item in definitions
            ),
            "source_summary": {"status": "UNAVAILABLE"},
            "run_summary": {"status": "UNAVAILABLE"},
            "asset_summary": {"status": "UNAVAILABLE"},
            "approval_summary": {"status": "UNAVAILABLE"},
            "platform_health": {"status": "UNAVAILABLE"},
            "recent_activity": [],
        }
        reader = self._source_reader
        summary = getattr(reader, "dashboard_summary", None) if reader is not None else None
        if callable(summary) and organization_id:
            with suppress(Exception):
                result.update(cast(dict[str, Any], sanitize_projection(summary(organization_id))))
        return result

    def connectors(self) -> list[dict[str, Any]]:
        return [sanitize_projection(asdict(item)) for item in self._catalog.list_definitions()]

    def connector(self, connector_key: str) -> dict[str, Any]:
        definition = self._catalog.get_definition(connector_key)
        if definition is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "connector was not found", 404)
        return cast(dict[str, Any], sanitize_projection(asdict(definition)))

    def sources(
        self,
        organization_id: str,
        principal_id: str,
        roles: frozenset[str],
        page_size: int,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        method = self._reader_method("list_sources", "sources")
        if cursor is not None or len(signature(method).parameters) > 4:
            items, next_cursor = method(organization_id, principal_id, roles, page_size, cursor)
        else:
            items, next_cursor = method(organization_id, principal_id, roles, page_size)
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], next_cursor

    def source(self, source_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("source", "source detail")
        try:
            args = (
                (source_id, organization_id)
                if len(signature(method).parameters) > 1
                else (source_id,)
            )
            return cast(dict[str, Any], sanitize_projection(method(*args)))
        except Exception as error:
            self._raise_safe(error)

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        method = self._reader_method("create_source", "source creation")
        vault = self._credential_vault
        credential = body.get("credential")
        if vault is None:
            self.unavailable("credential vault")
        if not isinstance(credential, dict):
            raise GatewayUnavailable(
                "MANAGEMENT_CREDENTIAL_INVALID", "Connector credential is required", 422
            )
        organization_id = str(body.get("organization_id", "")).strip()
        actor = str(body.get("requested_by", "")).strip()
        connector_key = str(body.get("connector_key", "")).strip()
        if not organization_id or not actor:
            raise GatewayUnavailable(
                "MANAGEMENT_CREDENTIAL_INVALID", "Credential context is required", 422
            )
        if (
            not str(body.get("technical_owner_id", "")).strip()
            or not str(body.get("business_owner_id", "")).strip()
        ):
            raise GatewayUnavailable(
                "MANAGEMENT_SOURCE_OWNER_REQUIRED",
                "Technical owner and business owner are required",
                422,
            )
        try:
            if connector_key == "mongodb":
                username = str(credential.get("username", "")).strip()
                password = str(credential.get("password", ""))
                auth_source = str(credential.get("auth_source", "admin")).strip()
                if not all((username, password, auth_source)):
                    raise ValueError("MongoDB credential fields are required")
                receipt = vault.store_username_password(
                    organization_id=organization_id,
                    username=username,
                    password=password,
                    auth_source=auth_source,
                    actor=actor,
                )
            elif connector_key == "google-drive":
                service_account_json = str(credential.get("service_account_json", ""))
                if not service_account_json:
                    raise ValueError("Google Drive service account is required")
                receipt = vault.store_service_account(
                    organization_id=organization_id,
                    service_account_json=service_account_json,
                    actor=actor,
                )
            else:
                raise ValueError("Connector credential contract is not available")
        except ValueError as error:
            raise GatewayUnavailable(
                "MANAGEMENT_CREDENTIAL_INVALID", "Connector credential is invalid", 422
            ) from error
        except OSError as error:
            raise GatewayUnavailable(
                "MANAGEMENT_CREDENTIAL_STORE_FAILED", "Credential could not be stored", 503
            ) from error
        sanitized = {key: value for key, value in body.items() if key != "credential"}
        sanitized["credential_ref"] = str(receipt.reference_id)
        try:
            result = method(sanitized)
        except Exception as error:
            vault.revoke(
                receipt.reference_id,
                organization_id,
                actor=actor,
                reason="source registration did not complete",
            )
            self._raise_safe(error)
        response = cast(dict[str, Any], sanitize_projection(result))
        response["credential_receipt"] = {
            "reference_id": str(receipt.reference_id),
            "credential_type": receipt.credential_type,
            "masked_identifier": receipt.masked_identifier,
            "created_at": receipt.created_at.isoformat(),
        }
        return response

    def request_run(
        self, source_id: str, kind: str, context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        method = self._reader_method("request_run", kind)
        try:
            if len(signature(method).parameters) == 2:
                # Compatibility for the isolated transition-reference manager. Production
                # facades receive the complete request context below.
                return cast(dict[str, Any], sanitize_projection(method(source_id, kind)))
            return cast(dict[str, Any], sanitize_projection(method(source_id, kind, context or {})))
        except Exception as error:
            self._raise_safe(error)

    def run(self, run_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("run", "runs")
        args = (run_id, organization_id) if len(signature(method).parameters) > 1 else (run_id,)
        try:
            return cast(dict[str, Any], sanitize_projection(method(*args)))
        except (LookupError, ValueError) as error:  # unknown or malformed run id: never a 500
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "run was not found", 404) from error

    def cancel_run(self, run_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("cancel", "run cancellation")
        args = (run_id, organization_id) if len(signature(method).parameters) > 1 else (run_id,)
        return cast(dict[str, Any], sanitize_projection(method(*args)))

    def retry_run(self, run_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("retry", "run retry")
        args = (run_id, organization_id) if len(signature(method).parameters) > 1 else (run_id,)
        return cast(dict[str, Any], sanitize_projection(method(*args)))

    def page(
        self,
        capability: str,
        organization_id: str = "",
        *,
        cursor: str | None = None,
        page_size: int | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        method = self._reader_method(f"list_{capability}", capability)
        parameter_count = len(signature(method).parameters)
        if page_size is not None and parameter_count >= 3:
            result = method(organization_id, cursor, page_size)
        elif parameter_count:
            result = method(organization_id)
        else:
            result = method()
        items, next_cursor = result
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], next_cursor

    def audit_events(
        self,
        organization_id: str,
        *,
        correlation_id: str | None = None,
        source_id: str | None = None,
        since: datetime | None = None,
        cursor: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Filtered Layer 1 audit (newest first); the merged cursor is owned by the caller."""
        method = self._reader_method("list_audit", "audit")
        parameters = signature(method).parameters
        try:
            if "correlation_id" in parameters:
                items, _cursor = method(
                    organization_id,
                    correlation_id=correlation_id,
                    source_id=source_id,
                    since=since,
                    cursor=cursor,
                    limit=limit + 1,
                )
            else:
                # Readers without filters (isolated managers): newest page, filtered upstream.
                items, _cursor = method(organization_id) if parameters else method()
        except Exception as error:
            self._raise_safe(error)
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items]

    def asset(self, asset_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("asset", "assets")
        args = (asset_id, organization_id) if len(signature(method).parameters) > 1 else (asset_id,)
        return cast(dict[str, Any], sanitize_projection(method(*args)))

    def candidate(self, candidate_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("candidate", "candidates")
        args = (
            (candidate_id, organization_id)
            if len(signature(method).parameters) > 1
            else (candidate_id,)
        )
        return cast(dict[str, Any], sanitize_projection(method(*args)))

    def review_asset(
        self, candidate_id: str, asset_id: str, body: dict[str, Any], actor: str
    ) -> dict[str, Any]:
        method = self._reader_method("review_asset", "candidate review")
        result = method(
            candidate_id,
            asset_id,
            decision=str(body.get("decision", "")),
            actor=actor,
            reason=str(body.get("reason", "")),
            expected_version=int(body.get("expected_version", -1)),
            organization_id=str(body.get("organization_id", "")),
            correlation_id=_optional_text(body.get("correlation_id")),
        )
        return cast(dict[str, Any], sanitize_projection(result))

    def decide_candidate(
        self, candidate_id: str, action: str, body: dict[str, Any], actor: str
    ) -> dict[str, Any]:
        method = self._reader_method("decide_candidate", "candidate decision")
        result = method(
            candidate_id,
            action=action,
            actor=actor,
            reason=str(body.get("reason", "")),
            expected_version=int(body.get("expected_version", -1)),
            organization_id=str(body.get("organization_id", "")),
            correlation_id=_optional_text(body.get("correlation_id")),
        )
        return cast(dict[str, Any], sanitize_projection(result))

    def publish_candidate(
        self, candidate_id: str, body: dict[str, Any], actor: str, idempotency_key: str
    ) -> dict[str, Any]:
        method = self._reader_method("publish", "candidate publication")
        try:
            result = method(
                candidate_id,
                actor=actor,
                reason=str(body.get("reason", "")),
                expected_version=int(body.get("expected_version", -1)),
                idempotency_key=idempotency_key,
                organization_id=str(body.get("organization_id", "")),
                correlation_id=_optional_text(body.get("correlation_id")),
            )
        except Exception as error:
            self._raise_safe(error)
        return cast(dict[str, Any], sanitize_projection(result))

    def manifests(
        self, source_id: str, organization_id: str = ""
    ) -> tuple[list[dict[str, Any]], str | None]:
        method = self._reader_method("manifests", "manifests")
        args = (
            (source_id, organization_id) if len(signature(method).parameters) > 1 else (source_id,)
        )
        items, cursor = method(*args)
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], cursor

    def handoff(self, manifest_id: str, organization_id: str = "") -> dict[str, Any]:
        method = self._reader_method("handoff", "handoff")
        args = (
            (manifest_id, organization_id)
            if len(signature(method).parameters) > 1
            else (manifest_id,)
        )
        try:
            return cast(dict[str, Any], sanitize_projection(method(*args)))
        except Exception as error:
            # Unknown manifest -> 404, expired/revoked read reference -> 409 (never a bare 500).
            self._raise_safe(error)

    def publication_event(self, manifest_id: str, organization_id: str) -> bytes:
        """Return the canonical Layer 1 event for an internal Layer 2 handoff."""
        method = self._reader_method("publication_event", "manifest publication event")
        try:
            payload = method(manifest_id, organization_id)
        except Exception as error:
            self._raise_safe(error)
        if not isinstance(payload, bytes):
            raise GatewayUnavailable(
                "MANAGEMENT_DEPENDENCY_FAILED", "publication event is invalid", 503
            )
        return payload

    @staticmethod
    def unavailable(capability: str) -> NoReturn:
        raise GatewayUnavailable(
            "MANAGEMENT_DEPENDENCY_UNAVAILABLE",
            f"{capability} is not composed for the current runtime profile",
        )

    @staticmethod
    def _raise_safe(error: Exception) -> NoReturn:
        if isinstance(error, GatewayUnavailable):
            raise error
        status = getattr(error, "status", None)
        code = getattr(error, "code", None)
        if isinstance(status, int) and isinstance(code, str):
            raise GatewayUnavailable(code, str(error), status) from error
        if isinstance(error, LookupError):
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", str(error), 404) from error
        if isinstance(error, (ValueError, KeyError)):
            raise GatewayUnavailable("MANAGEMENT_REQUEST_INVALID", str(error), 422) from error
        raise GatewayUnavailable(
            "MANAGEMENT_DEPENDENCY_FAILED", "management operation failed", 503
        ) from error


#: L3-M04 purpose for Control Plane catalog reads (heads, lineage); see L3 authorizer.
LAYER3_CATALOG_PURPOSE = "OPERATIONS_CATALOG"


class Layer3OperationsFacade:
    """Safe L5 projection over the M04 public status/resync/head/lineage use cases."""

    def __init__(
        self,
        status_reader: Any,
        resync_writer: Any,
        head_reader: Any | None = None,
        lineage_reader: Any | None = None,
    ) -> None:
        self._status_reader = status_reader
        self._resync_writer = resync_writer
        self._head_reader = head_reader
        self._lineage_reader = lineage_reader

    @property
    def lineage_available(self) -> bool:
        return self._lineage_reader is not None

    def heads(
        self,
        *,
        organization_id: str,
        principal_id: str,
        correlation_id: str,
        scope_keys: tuple[str, ...],
    ) -> dict[str, dict[str, Any]]:
        """scope -> safe L3-M04 head (status, manifest id/version/checksum, receipt id)."""
        if self._head_reader is None:
            return {}
        heads: dict[str, dict[str, Any]] = {}
        for scope_key in scope_keys:
            try:
                result = self._head_reader.execute(
                    HeadReadRequestV1(
                        organization_id=organization_id,
                        scope_key=scope_key,
                        correlation_id=correlation_id,
                        principal_id=principal_id,
                        purpose_code=LAYER3_CATALOG_PURPOSE,
                    )
                )
            except Exception as error:
                code = getattr(error, "code", None)
                heads[scope_key] = {
                    "status": "DENIED" if code == "L3-M04-DENIED" else "UNAVAILABLE",
                    "safe_error_code": code if isinstance(code, str) else "L3_HEAD_READ_FAILED",
                }
                continue
            heads[scope_key] = result.model_dump(
                mode="json",
                include={
                    "status",
                    "manifest_id",
                    "manifest_version",
                    "manifest_checksum",
                    "receipt_id",
                    "receipt_checksum",
                    "safe_error_code",
                },
            )
        return heads

    def lineage(
        self,
        *,
        organization_id: str,
        principal_id: str,
        correlation_id: str,
        request: LineageTraceRequest,
    ) -> dict[str, Any]:
        if self._lineage_reader is None:
            raise GatewayUnavailable(
                "LAYER3_LINEAGE_UNAVAILABLE", "Layer 3 lineage read is not composed", 503
            )
        try:
            return trace_lineage(
                self._lineage_reader.execute,
                organization_id=organization_id,
                principal_id=principal_id,
                correlation_id=correlation_id,
                purpose_code=LAYER3_CATALOG_PURPOSE,
                request=request,
            )
        except Exception as error:
            if getattr(error, "code", None) == "L3-M04-DENIED":
                raise GatewayUnavailable(
                    "MANAGEMENT_FORBIDDEN", "operation is forbidden", 403
                ) from error
            GatewayService._raise_safe(error)

    def status(
        self, *, organization_id: str, principal_id: str, correlation_id: str
    ) -> Layer3StatusView:
        try:
            result = self._status_reader.execute(
                StatusQueryV1(
                    organization_id=organization_id,
                    principal_id=principal_id,
                    correlation_id=correlation_id,
                    purpose_code="OPERATIONS_STATUS",
                )
            )
            excluded = {"contract", "schema_version", "organization_id", "correlation_id"}
            return Layer3StatusView.model_validate(result.model_dump(exclude=excluded))
        except Exception as error:
            if getattr(error, "code", None) == "L3-M04-DENIED":
                raise GatewayUnavailable(
                    "MANAGEMENT_FORBIDDEN", "operation is forbidden", 403
                ) from error
            GatewayService._raise_safe(error)

    def resync(
        self,
        *,
        organization_id: str,
        principal_id: str,
        correlation_id: str,
        idempotency_key: str,
        payload: Layer3ResyncRequest,
    ) -> Layer3ResyncAccepted:
        try:
            result = self._resync_writer.execute(
                ResyncCommandV1.model_validate(
                    {
                        "organization_id": organization_id,
                        "principal_id": principal_id,
                        "correlation_id": correlation_id,
                        "purpose_code": "OPERATIONS_RESYNC",
                        "idempotency_key": idempotency_key,
                        **payload.model_dump(exclude_none=True),
                    }
                )
            )
            excluded = {"contract", "schema_version", "organization_id", "correlation_id"}
            return Layer3ResyncAccepted.model_validate(result.model_dump(exclude=excluded))
        except Exception as error:
            if getattr(error, "code", None) == "L3-M04-DENIED":
                raise GatewayUnavailable(
                    "MANAGEMENT_FORBIDDEN", "operation is forbidden", 403
                ) from error
            GatewayService._raise_safe(error)
