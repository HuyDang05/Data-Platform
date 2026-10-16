"""Gateway queries over versioned public module contracts."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, NoReturn, Protocol, cast

from data_platform.layer1.connector_adapters.application.catalog import ConnectorCatalogService

from .domain import sanitize_projection


class GatewayUnavailable(RuntimeError):
    def __init__(self, code: str, detail: str, status_code: int = 503) -> None:
        super().__init__(detail)
        self.code, self.detail, self.status_code = code, detail, status_code


class SourceReader(Protocol):
    def list_sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]: ...

    def source(self, source_id: str) -> dict[str, Any]: ...
    def create_source(self, body: dict[str, Any]) -> dict[str, Any]: ...
    def request_run(self, source_id: str, kind: str) -> dict[str, Any]: ...
    def run(self, run_id: str) -> dict[str, Any]: ...
    def cancel(self, run_id: str) -> dict[str, Any]: ...
    def retry(self, run_id: str) -> dict[str, Any]: ...
    def list_runs(self) -> tuple[list[dict[str, Any]], str | None]: ...
    def list_assets(self) -> tuple[list[dict[str, Any]], str | None]: ...
    def asset(self, asset_id: str) -> dict[str, Any]: ...
    def list_candidates(self) -> tuple[list[dict[str, Any]], str | None]: ...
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
    def audit(self) -> tuple[list[dict[str, Any]], str | None]: ...


class GatewayService:
    def __init__(
        self, catalog: ConnectorCatalogService, source_reader: SourceReader | None = None
    ) -> None:
        self._catalog = catalog
        self._source_reader = source_reader

    def dashboard(self) -> dict[str, Any]:
        definitions = self._catalog.list_definitions()
        return {
            "connector_count": len(definitions),
            "available_connector_count": sum(
                item.runtime_status.value == "AVAILABLE" for item in definitions
            ),
            "source_summary": {"status": "UNAVAILABLE"},
            "run_summary": {"status": "UNAVAILABLE"},
        }

    def connectors(self) -> list[dict[str, Any]]:
        return [sanitize_projection(asdict(item)) for item in self._catalog.list_definitions()]

    def connector(self, connector_key: str) -> dict[str, Any]:
        definition = self._catalog.get_definition(connector_key)
        if definition is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "connector was not found", 404)
        return cast(dict[str, Any], sanitize_projection(asdict(definition)))

    def sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        reader = self._source_reader
        if reader is None:
            self.unavailable("sources")
        items, cursor = reader.list_sources(organization_id, principal_id, roles, page_size)
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], cursor

    def source(self, source_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("sources")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.source(source_id)))

    def create_source(self, body: dict[str, Any]) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("sources")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.create_source(body)))

    def request_run(self, source_id: str, kind: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable(kind)
        return cast(
            dict[str, Any], sanitize_projection(self._source_reader.request_run(source_id, kind))
        )

    def run(self, run_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("runs")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.run(run_id)))

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("runs")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.cancel(run_id)))

    def retry_run(self, run_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("runs")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.retry(run_id)))

    def page(self, capability: str) -> tuple[list[dict[str, Any]], str | None]:
        if self._source_reader is None:
            self.unavailable(capability)
        method = getattr(self._source_reader, f"list_{capability}")
        items, cursor = method()
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], cursor

    def asset(self, asset_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("assets")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.asset(asset_id)))

    def candidate(self, candidate_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("candidates")
        return cast(
            dict[str, Any], sanitize_projection(self._source_reader.candidate(candidate_id))
        )

    def review_asset(
        self, candidate_id: str, asset_id: str, body: dict[str, Any], actor: str
    ) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("candidates")
        result = self._source_reader.review_asset(
            candidate_id,
            asset_id,
            decision=str(body.get("decision", "")),
            actor=actor,
            reason=str(body.get("reason", "")),
        )
        return cast(dict[str, Any], sanitize_projection(result))

    def decide_candidate(
        self, candidate_id: str, action: str, body: dict[str, Any], actor: str
    ) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("candidates")
        result = self._source_reader.decide_candidate(
            candidate_id, action=action, actor=actor, reason=str(body.get("reason", ""))
        )
        return cast(dict[str, Any], sanitize_projection(result))

    def publish_candidate(
        self, candidate_id: str, body: dict[str, Any], actor: str, idempotency_key: str
    ) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("candidates")
        result = self._source_reader.publish(
            candidate_id,
            actor=actor,
            reason=str(body.get("reason", "")),
            expected_version=int(body.get("expected_version", -1)),
            idempotency_key=idempotency_key,
        )
        return cast(dict[str, Any], sanitize_projection(result))

    def manifests(self, source_id: str) -> tuple[list[dict[str, Any]], str | None]:
        if self._source_reader is None:
            self.unavailable("manifests")
        items, cursor = self._source_reader.manifests(source_id)
        return [cast(dict[str, Any], sanitize_projection(item)) for item in items], cursor

    def handoff(self, manifest_id: str) -> dict[str, Any]:
        if self._source_reader is None:
            self.unavailable("handoff")
        return cast(dict[str, Any], sanitize_projection(self._source_reader.handoff(manifest_id)))

    @staticmethod
    def unavailable(capability: str) -> NoReturn:
        raise GatewayUnavailable(
            "MANAGEMENT_DEPENDENCY_UNAVAILABLE",
            f"{capability} is not composed for the current runtime profile",
        )
