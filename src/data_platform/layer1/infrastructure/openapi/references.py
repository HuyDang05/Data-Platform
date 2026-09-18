"""Bounded OpenAPI $ref graph with allowlist, budgets, and cycle detection."""

from __future__ import annotations

from posixpath import dirname, normpath
from posixpath import join as posix_join
from typing import Any
from urllib.parse import urlsplit

from data_platform.layer1.application.ports.connector import CapabilityDiscoveryIssue
from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.application.ports.metadata_document import MetadataDocumentFetcher
from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode
from data_platform.layer1.domain.metadata import IssueCode, IssueSeverity
from data_platform.layer1.domain.source import OpenApiSourceConfiguration
from data_platform.layer1.infrastructure.openapi.documents import parse_openapi_document
from data_platform.layer1.infrastructure.openapi.fetcher import origin_of


class OpenApiReferenceGraph:
    def __init__(
        self,
        fetcher: MetadataDocumentFetcher,
        configuration: OpenApiSourceConfiguration,
        credential: ResolvedHttpCredential,
    ) -> None:
        self._fetcher = fetcher
        self._configuration = configuration
        self._credential = credential
        self._documents: dict[str, dict[str, Any]] = {}
        self._bytes_used = 0
        self.issues: list[CapabilityDiscoveryIssue] = []
        self._stack: list[str] = []

    def load_root(self) -> tuple[dict[str, Any], str]:
        fetched = self._fetcher.fetch(
            self._configuration.document_reference,
            self._credential,
            max_bytes=self._configuration.max_document_bytes,
        )
        self._bytes_used += len(fetched.content)
        parsed = parse_openapi_document(fetched.content)
        self._documents[fetched.canonical_reference] = parsed
        return parsed, fetched.checksum_sha256

    def resolve(self, current_uri: str, value: Any, *, depth: int = 0) -> Any:
        if depth > self._configuration.max_reference_depth:
            self._issue(
                IssueCode.OPENAPI_REFERENCE_BUDGET_EXCEEDED,
                "OpenAPI reference depth exceeded the configured budget",
                current_uri,
            )
            return {"unresolved": True, "reason": "DEPTH"}
        if not isinstance(value, dict):
            if isinstance(value, list):
                return [self.resolve(current_uri, item, depth=depth + 1) for item in value]
            return value
        reference = value.get("$ref")
        if isinstance(reference, str) and len(value) == 1:
            return self._resolve_ref(current_uri, reference, depth=depth)
        return {
            key: self.resolve(current_uri, item, depth=depth + 1)
            for key, item in value.items()
            if key != "$ref"
        }

    def _resolve_ref(self, current_uri: str, reference: str, *, depth: int) -> Any:
        target = self._join(current_uri, reference)
        if target in self._stack:
            self._issue(
                IssueCode.OPENAPI_REFERENCE_CIRCULAR,
                "OpenAPI reference graph contains a cycle",
                target,
            )
            return {"unresolved": True, "reason": "CIRCULAR", "$ref": reference}
        try:
            document_uri, pointer = self._split(target)
            document = self._require_document(document_uri, current_uri)
        except CapabilityContractError as error:
            code = (
                IssueCode.OPENAPI_REFERENCE_BLOCKED
                if error.code == Layer1V3ErrorCode.OPENAPI_REFERENCE_BLOCKED.value
                else IssueCode.OPENAPI_REFERENCE_UNRESOLVED
            )
            self._issue(code, error.message, target)
            return {"unresolved": True, "reason": code.value, "$ref": reference}
        node: Any = document
        for segment in pointer:
            if not isinstance(node, dict) or segment not in node:
                self._issue(
                    IssueCode.OPENAPI_REFERENCE_UNRESOLVED,
                    "OpenAPI reference target does not exist",
                    target,
                )
                return {"unresolved": True, "reason": "MISSING", "$ref": reference}
            node = node[segment]
        self._stack.append(target)
        try:
            return self.resolve(document_uri, node, depth=depth + 1)
        finally:
            self._stack.pop()

    def _require_document(self, document_uri: str, current_uri: str) -> dict[str, Any]:
        if document_uri not in self._documents:
            if document_uri != current_uri.split("#", 1)[0]:
                self._assert_allowed(document_uri, current_uri)
            self._load_document(document_uri)
        return self._documents[document_uri]

    def _load_document(self, document_uri: str) -> tuple[dict[str, Any], str]:
        if len(self._documents) >= self._configuration.max_documents:
            raise CapabilityContractError(
                Layer1V3ErrorCode.OPENAPI_DOCUMENT_TOO_LARGE,
                "OpenAPI reference document budget was exceeded",
            )
        fetched = self._fetcher.fetch(
            document_uri,
            self._credential,
            max_bytes=self._configuration.max_document_bytes,
        )
        self._bytes_used += len(fetched.content)
        if self._bytes_used > self._configuration.max_total_bytes:
            raise CapabilityContractError(
                Layer1V3ErrorCode.OPENAPI_DOCUMENT_TOO_LARGE,
                "OpenAPI reference byte budget was exceeded",
            )
        try:
            parsed = parse_openapi_document(fetched.content)
        except CapabilityContractError:
            parsed = self._parse_fragment(fetched.content)
        self._documents[fetched.canonical_reference] = parsed
        return parsed, fetched.checksum_sha256

    def _parse_fragment(self, content: bytes) -> dict[str, Any]:
        import json

        import yaml

        from data_platform.layer1.infrastructure.openapi.documents import (
            _reject_duplicate_keys,
            _UniqueLoader,
        )

        text = content.decode("utf-8")
        loaded: Any
        if text.lstrip().startswith("{"):
            loaded = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        else:
            loaded = yaml.load(text, Loader=_UniqueLoader)  # noqa: S506
        if not isinstance(loaded, dict):
            raise CapabilityContractError(
                Layer1V3ErrorCode.OPENAPI_DOCUMENT_INVALID,
                "Referenced OpenAPI document must be an object",
            )
        return loaded

    def _assert_allowed(self, document_uri: str, current_uri: str) -> None:
        if document_uri.startswith("https://"):
            origin = origin_of(document_uri)
            if origin not in self._configuration.allowed_origins:
                raise CapabilityContractError(
                    Layer1V3ErrorCode.OPENAPI_REFERENCE_BLOCKED,
                    "External OpenAPI reference is outside the allowlist",
                )
            return
        if document_uri.startswith("fixture://"):
            if (
                not self._configuration.allow_relative
                and document_uri != current_uri.split("#", 1)[0]
            ):
                raise CapabilityContractError(
                    Layer1V3ErrorCode.OPENAPI_REFERENCE_BLOCKED,
                    "Relative OpenAPI references are not allowed",
                )
            return
        raise CapabilityContractError(
            Layer1V3ErrorCode.OPENAPI_REFERENCE_BLOCKED,
            "OpenAPI reference scheme is not approved",
        )

    def _join(self, current_uri: str, reference: str) -> str:
        if reference.startswith("#"):
            return f"{current_uri.split('#', 1)[0]}{reference}"
        if "://" in reference:
            return reference
        base = current_uri.split("#", 1)[0]
        if base.startswith("fixture://"):
            prefix, path = "fixture://", base[len("fixture://") :]
            joined = normpath(posix_join(dirname(path), reference))
            if joined.startswith(".."):
                raise CapabilityContractError(
                    Layer1V3ErrorCode.OPENAPI_REFERENCE_BLOCKED,
                    "Relative OpenAPI reference escaped the managed root",
                )
            return prefix + joined.replace("\\", "/")
        parts = urlsplit(base)
        joined = normpath(posix_join(dirname(parts.path), reference))
        return f"{parts.scheme}://{parts.netloc}{joined}"

    def _split(self, target: str) -> tuple[str, tuple[str, ...]]:
        document_uri, fragment = (*target.split("#", 1), "")[:2]
        if not fragment:
            return document_uri, ()
        pointer = tuple(
            segment.replace("~1", "/").replace("~0", "~")
            for segment in fragment.strip("/").split("/")
            if segment
        )
        return document_uri, pointer

    def _issue(self, code: IssueCode, message: str, reference: str) -> None:
        location = reference if len(reference) <= 2048 else reference[:2048]
        key = (code, location)
        if any((item.code, item.document_location) == key for item in self.issues):
            return
        self.issues.append(
            CapabilityDiscoveryIssue(
                code=code,
                severity=IssueSeverity.WARNING,
                safe_message=message[:256],
                subject_kind="DOCUMENT",
                subject_reference="openapi.yaml",
                document_location=location,
            )
        )
