"""Approved metadata-document acquisition for OpenAPI discovery."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

from data_platform.layer1.application.ports.credentials import ResolvedHttpCredential
from data_platform.layer1.application.ports.metadata_document import MetadataDocument
from data_platform.layer1.contracts.errors import CapabilityContractError, Layer1V3ErrorCode

FIXTURE_PREFIX = "fixture://f003/openapi/"
DEFAULT_FIXTURE_ROOT = Path("infra/fixtures/openapi")
APPROVED_FIXTURE_ORIGIN = "https://fixtures.data-platform.local"
BUSINESS_PREFIXES = ("https://api.customer-returns.example.invalid/",)


class CountingMetadataDocumentFetcher:
    """Fetch only managed fixtures or allowlisted HTTPS metadata documents."""

    def __init__(
        self,
        *,
        fixture_root: Path | None = None,
        extra_documents: Mapping[str, bytes] | None = None,
        business_prefixes: Sequence[str] = BUSINESS_PREFIXES,
        approved_https_map: Mapping[str, Path] | None = None,
    ) -> None:
        self._fixture_root = (fixture_root or DEFAULT_FIXTURE_ROOT).resolve()
        self._extra = dict(extra_documents or {})
        self._business_prefixes = tuple(business_prefixes)
        self._https_map = dict(approved_https_map or {})
        if not self._https_map:
            common = self._fixture_root / "external" / "common.yaml"
            self._https_map[f"{APPROVED_FIXTURE_ORIGIN}/openapi/common.yaml"] = common
        self.spec_document_requests = 0
        self.external_reference_requests = 0
        self.business_operation_requests = 0
        self._root_reference: str | None = None

    def reset_counters(self, *, root_reference: str | None = None) -> None:
        self.spec_document_requests = 0
        self.external_reference_requests = 0
        self.business_operation_requests = 0
        self._root_reference = root_reference

    def fetch(
        self,
        reference: str,
        credential: ResolvedHttpCredential,
        *,
        max_bytes: int,
    ) -> MetadataDocument:
        del credential
        document_uri = reference.split("#", 1)[0]
        if any(document_uri.startswith(prefix) for prefix in self._business_prefixes):
            self.business_operation_requests += 1
            raise CapabilityContractError(
                Layer1V3ErrorCode.SCOPE_VIOLATION,
                "Business REST operations cannot be called during discovery",
            )
        content = self._read(document_uri)
        if len(content) > max_bytes:
            raise CapabilityContractError(
                Layer1V3ErrorCode.OPENAPI_DOCUMENT_TOO_LARGE,
                "OpenAPI document exceeds the configured size budget",
            )
        if self._root_reference is None or document_uri == self._root_reference.split("#", 1)[0]:
            self.spec_document_requests += 1
        elif document_uri.startswith("https://"):
            self.external_reference_requests += 1
        else:
            self.spec_document_requests += 1
        media_type = (
            "application/yaml" if document_uri.endswith((".yaml", ".yml")) else "application/json"
        )
        return MetadataDocument(
            content=content,
            canonical_reference=document_uri,
            checksum_sha256=hashlib.sha256(content).hexdigest(),
            media_type=media_type,
        )

    def _read(self, document_uri: str) -> bytes:
        if document_uri in self._extra:
            return self._extra[document_uri]
        if document_uri.startswith(FIXTURE_PREFIX):
            return self._read_fixture(document_uri[len(FIXTURE_PREFIX) :])
        mapped = self._https_map.get(document_uri)
        if mapped is not None:
            return mapped.read_bytes()
        if document_uri.startswith("https://"):
            raise CapabilityContractError(
                Layer1V3ErrorCode.OPENAPI_REFERENCE_BLOCKED,
                "HTTPS metadata origin is not approved",
            )
        raise CapabilityContractError(
            Layer1V3ErrorCode.OPENAPI_REFERENCE_UNRESOLVED,
            "OpenAPI document reference could not be resolved",
        )

    def _read_fixture(self, relative: str) -> bytes:
        candidate = (self._fixture_root / relative).resolve()
        if not str(candidate).startswith(str(self._fixture_root)) or not candidate.is_file():
            raise CapabilityContractError(
                Layer1V3ErrorCode.OPENAPI_REFERENCE_UNRESOLVED,
                "Managed OpenAPI fixture was not found",
            )
        return candidate.read_bytes()


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return ""
    return f"{parts.scheme}://{parts.netloc}"
