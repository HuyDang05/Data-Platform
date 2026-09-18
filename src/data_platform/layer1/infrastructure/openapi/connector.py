"""OpenAPI 3.1.1 metadata-only connector."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Any

from data_platform.layer1.application.ports.connector import (
    CapabilityConnectionTestObservation,
    CapabilityDiscoveryIssue,
    CapabilityDiscoveryScan,
)
from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.application.ports.metadata_document import MetadataDocumentFetcher
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    IssueCode,
    IssueSeverity,
)
from data_platform.layer1.domain.scope import CapabilityDiscoveryScope
from data_platform.layer1.domain.source import (
    OpenApiSourceConfiguration,
    ProtocolSourceConfiguration,
)
from data_platform.layer1.infrastructure.openapi.documents import parse_openapi_document
from data_platform.layer1.infrastructure.openapi.fetcher import CountingMetadataDocumentFetcher
from data_platform.layer1.infrastructure.openapi.references import OpenApiReferenceGraph
from data_platform.shared.kernel.clock import Clock

HTTP_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
_TEMPLATE = re.compile(r"\{[^}]+\}")


def normalize_identity_path(path: str) -> str:
    return _TEMPLATE.sub("{}", path)


class DirectOpenApiConnector:
    def __init__(
        self,
        clock: Clock,
        fetcher: MetadataDocumentFetcher | None = None,
    ) -> None:
        self._clock = clock
        self._fetcher = fetcher or CountingMetadataDocumentFetcher()

    def test_connection(
        self,
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> CapabilityConnectionTestObservation:
        del scope, deadline_at
        typed = OpenApiSourceConfiguration.from_protocol(configuration)
        self._reset_counters(typed.document_reference)
        document = self._fetcher.fetch(
            typed.document_reference,
            credential,
            max_bytes=typed.max_document_bytes,
        )
        parsed = parse_openapi_document(document.content)
        raw_info = parsed.get("info")
        info = raw_info if isinstance(raw_info, dict) else {}
        return CapabilityConnectionTestObservation(
            profile="3.1.1",
            tested_at=self._clock.now(),
            server_identity=str(info.get("title") or "openapi"),
        )

    def collect_metadata(
        self,
        configuration: ProtocolSourceConfiguration,
        credential: ResolvedHttpCredential,
        scope: CapabilityDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> CapabilityDiscoveryScan:
        del deadline_at
        typed = OpenApiSourceConfiguration.from_protocol(configuration)
        self._reset_counters(typed.document_reference)
        graph = OpenApiReferenceGraph(self._fetcher, typed, credential)
        document, checksum = graph.load_root()
        root_uri = typed.document_reference.split("#", 1)[0]
        service = _service_metadata(document)
        paths = document.get("paths")
        if not isinstance(paths, dict):
            paths = {}
        observations: list[CanonicalCapabilityMetadata] = []
        examined = 0
        included = 0
        excluded = 0
        identity_owners: dict[tuple[str, str], str] = {}
        operation_ids: dict[str, list[tuple[str, str]]] = {}
        collisions: set[tuple[str, str]] = set()

        for path, raw_item in paths.items():
            if not isinstance(path, str) or not isinstance(raw_item, dict):
                continue
            item = graph.resolve(root_uri, raw_item)
            if not isinstance(item, dict):
                continue
            shared_parameters = (
                item.get("parameters") if isinstance(item.get("parameters"), list) else []
            )
            for method in HTTP_METHODS:
                operation = item.get(method)
                if not isinstance(operation, dict):
                    continue
                examined += 1
                tags = tuple(str(tag) for tag in operation.get("tags", []) if isinstance(tag, str))
                if not scope.includes(method.upper(), path, tags):
                    excluded += 1
                    continue
                included += 1
                identity_path = normalize_identity_path(path)
                identity_key = (method.upper(), identity_path)
                pointer = _pointer(path, method)
                if identity_key in identity_owners:
                    collisions.add(identity_key)
                    graph.issues.append(
                        CapabilityDiscoveryIssue(
                            code=IssueCode.DUPLICATE_CAPABILITY_IDENTITY,
                            severity=IssueSeverity.WARNING,
                            safe_message="Equivalent path templates collide and are not promoted",
                            subject_kind="API_OPERATION",
                            subject_reference=f"{method.upper()} {path}",
                            document_location=pointer,
                        )
                    )
                    continue
                identity_owners[identity_key] = pointer
                operation_id = operation.get("operationId")
                if isinstance(operation_id, str) and operation_id:
                    operation_ids.setdefault(operation_id, []).append((method.upper(), path))
                resolved_operation = graph.resolve(root_uri, operation)
                if not isinstance(resolved_operation, dict):
                    resolved_operation = operation
                identity = ApiOperationIdentity(method.upper(), identity_path)
                display = (
                    operation_id
                    if isinstance(operation_id, str) and operation_id
                    else f"{method.upper()} {path}"
                )
                parameters = _parameters(shared_parameters, resolved_operation.get("parameters"))
                observations.append(
                    CanonicalCapabilityMetadata(
                        asset_type=AssetType.API_OPERATION,
                        identity=identity,
                        display_name=str(display)[:1024],
                        metadata={
                            "operation_id": operation_id if isinstance(operation_id, str) else None,
                            "summary": resolved_operation.get("summary"),
                            "tags": list(tags),
                            "deprecated": bool(resolved_operation.get("deprecated", False)),
                            "parameters": parameters,
                            "request_bodies": _request_bodies(
                                resolved_operation.get("requestBody")
                            ),
                            "responses": _responses(resolved_operation.get("responses")),
                            "security_requirements": _security(resolved_operation.get("security")),
                            "callbacks": _callbacks(resolved_operation.get("callbacks")),
                            "service": service,
                            "specification": {
                                "profile": "3.1.1",
                                "document_checksum": checksum,
                            },
                        },
                        provenance={
                            "document_reference": root_uri,
                            "json_pointer": pointer,
                            "declared_path": path,
                        },
                    )
                )

        promoted: list[CanonicalCapabilityMetadata] = []
        for observation in observations:
            observed_identity = observation.identity
            if not isinstance(observed_identity, ApiOperationIdentity):
                continue
            key = (observed_identity.method, observed_identity.path)
            if key in collisions:
                continue
            promoted.append(observation)
        for operation_id, owners in operation_ids.items():
            if len(owners) < 2:
                continue
            graph.issues.append(
                CapabilityDiscoveryIssue(
                    code=IssueCode.DUPLICATE_OPERATION_ID,
                    severity=IssueSeverity.WARNING,
                    safe_message="Duplicate operationId values were catalogued separately",
                    subject_kind="DOCUMENT",
                    subject_reference="openapi.yaml",
                    document_location=operation_id,
                )
            )

        fetcher = self._fetcher
        spec_requests = getattr(fetcher, "spec_document_requests", 0)
        external_requests = getattr(fetcher, "external_reference_requests", 0)
        business_requests = getattr(fetcher, "business_operation_requests", 0)
        warning_count = sum(1 for issue in graph.issues if issue.severity is IssueSeverity.WARNING)
        return CapabilityDiscoveryScan(
            observations=tuple(promoted),
            examined_count=examined,
            included_count=included,
            excluded_count=excluded,
            warning_count=warning_count,
            invalid_count=0,
            issues=tuple(graph.issues),
            is_complete=True,
            document_checksum=checksum,
            raw_snapshot_ref=root_uri,
            service=service,
            spec_document_requests=spec_requests,
            external_reference_requests=external_requests,
            business_operation_requests=business_requests,
        )

    def _reset_counters(self, root_reference: str) -> None:
        reset = getattr(self._fetcher, "reset_counters", None)
        if callable(reset):
            reset(root_reference=root_reference)


def _service_metadata(document: dict[str, Any]) -> dict[str, object]:
    raw_info = document.get("info")
    info = raw_info if isinstance(raw_info, dict) else {}
    schemes = document.get("components", {})
    security_schemes = schemes.get("securitySchemes") if isinstance(schemes, dict) else {}
    raw_servers = document.get("servers")
    servers = raw_servers if isinstance(raw_servers, list) else []
    return {
        "title": info.get("title"),
        "description": info.get("description"),
        "api_version": info.get("version"),
        "security_scheme_names": sorted(security_schemes)
        if isinstance(security_schemes, dict)
        else [],
        "servers": [
            item.get("url")
            for item in servers
            if isinstance(item, dict) and isinstance(item.get("url"), str)
        ],
    }


def _pointer(path: str, method: str) -> str:
    escaped = path.replace("~", "~0").replace("/", "~1")
    return f"/paths/{escaped}/{method}"


def _parameters(shared: Any, local: Any) -> list[dict[str, object]]:
    collected: list[dict[str, object]] = []
    for item in (*(shared or []), *(local if isinstance(local, list) else [])):
        if not isinstance(item, dict):
            continue
        raw_schema = item.get("schema")
        schema = raw_schema if isinstance(raw_schema, dict) else {}
        collected.append(
            {
                "name": item.get("name"),
                "in": item.get("in"),
                "required": bool(item.get("required", False)),
                "schema_type": schema.get("type"),
            }
        )
    return collected


def _request_bodies(body: Any) -> list[dict[str, object]]:
    if not isinstance(body, dict):
        return []
    raw_content = body.get("content")
    content = raw_content if isinstance(raw_content, dict) else {}
    entries: list[dict[str, object]] = []
    for content_type, media in content.items():
        schema = media.get("schema") if isinstance(media, dict) else None
        entries.append(
            {
                "required": bool(body.get("required", False)),
                "content_type": content_type,
                "schema": schema if isinstance(schema, dict) else None,
            }
        )
    return entries


def _responses(responses: Any) -> list[dict[str, object]]:
    if not isinstance(responses, dict):
        return []
    entries: list[dict[str, object]] = []
    for status, body in responses.items():
        if not isinstance(body, dict):
            continue
        raw_content = body.get("content")
        content = raw_content if isinstance(raw_content, dict) else {}
        content_types = tuple(content)
        schema = None
        if content_types:
            first = content[content_types[0]]
            if isinstance(first, dict) and isinstance(first.get("schema"), dict):
                schema = first["schema"]
        entries.append(
            {
                "status": str(status),
                "description": body.get("description"),
                "content_types": list(content_types),
                "schema": schema,
            }
        )
    return entries


def _security(security: Any) -> list[dict[str, object]]:
    if not isinstance(security, list):
        return []
    return [item for item in security if isinstance(item, dict)]


def _callbacks(callbacks: Any) -> list[dict[str, object]]:
    if not isinstance(callbacks, dict):
        return []
    return [{"name": name} for name in callbacks]


def document_checksum(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
