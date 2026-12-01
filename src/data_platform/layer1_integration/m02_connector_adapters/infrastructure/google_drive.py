"""Restricted Google Drive v3 metadata client.

Only ``files.get`` and ``files.list`` are represented. Content/media/export operations are not
part of this adapter surface.
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Mapping
from typing import Any

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    ServiceAccountMaterial,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.errors import (
    ProviderMetadataError,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    OperationalSourceConfigV1,
)

DRIVE_METADATA_READONLY_SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"


class RestrictedGoogleDriveMetadataClient:
    """Small allow-listed wrapper around Drive API v3 metadata resources."""

    def __init__(
        self,
        service: Any,
        *,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
        max_attempts: int = 3,
    ) -> None:
        self._service = service
        self._sleep = sleep
        self._jitter = jitter
        self._max_attempts = max_attempts

    def get_file(self, **kwargs: Any) -> Mapping[str, Any]:
        request = self._service.files().get(**kwargs)
        return self._execute(request)

    def list_files(self, **kwargs: Any) -> Mapping[str, Any]:
        request = self._service.files().list(**kwargs)
        return self._execute(request)

    def _execute(self, request: Any) -> Mapping[str, Any]:
        for attempt in range(1, self._max_attempts + 1):
            try:
                result = request.execute(num_retries=0)
                if not isinstance(result, Mapping):
                    raise ProviderMetadataError(None, "L1-PROVIDER-PROTOCOL")
                return result
            except TimeoutError as error:
                raise ProviderMetadataError(None, "L1-PROVIDER-TIMEOUT") from error
            except HttpError as error:
                status = int(getattr(error.resp, "status", 0) or 0)
                retryable = status == 429 or 500 <= status <= 599
                if retryable and attempt < self._max_attempts:
                    self._sleep((2 ** (attempt - 1)) * 0.25 + self._jitter() * 0.1)
                    continue
                raise ProviderMetadataError(status, self._code(status, error)) from None
            except ProviderMetadataError:
                raise
            except Exception as error:
                name = type(error).__name__.lower()
                code = "L1-PROVIDER-TIMEOUT" if "timeout" in name else "L1-PROVIDER-FAILED"
                raise ProviderMetadataError(None, code) from error
        raise ProviderMetadataError(None, "L1-PROVIDER-FAILED")  # pragma: no cover

    @staticmethod
    def _code(status: int, error: HttpError) -> str:
        if status == 403:
            try:
                payload = json.loads(error.content.decode("utf-8"))
                details = payload.get("error", {}).get("errors", [])
                reasons = {
                    str(item.get("reason", "")) for item in details if isinstance(item, Mapping)
                }
            except (AttributeError, UnicodeDecodeError, json.JSONDecodeError):
                reasons = set()
            if reasons & {
                "dailyLimitExceeded",
                "quotaExceeded",
                "rateLimitExceeded",
                "userRateLimitExceeded",
            }:
                return "L1-PROVIDER-QUOTA"
        return {
            400: "L1-INVALID-SCOPE",
            401: "L1-CREDENTIAL-FAILED",
            403: "L1-PROVIDER-FORBIDDEN",
            404: "L1-SCOPE-NOT-FOUND",
            429: "L1-PROVIDER-RATE-LIMIT",
        }.get(status, "L1-PROVIDER-UNAVAILABLE" if status >= 500 else "L1-PROVIDER-FAILED")

    def close(self) -> None:
        close = getattr(self._service, "close", None)
        if callable(close):
            close()


class GoogleDriveClientFactory:
    """Create one metadata-only client from server-resolved Service Account material."""

    def __call__(
        self, material: ServiceAccountMaterial, config: OperationalSourceConfigV1
    ) -> RestrictedGoogleDriveMetadataClient:
        del config
        credentials = Credentials.from_service_account_info(  # type: ignore[no-untyped-call]
            material.info,
            scopes=[DRIVE_METADATA_READONLY_SCOPE],
        )
        service = build(
            "drive",
            "v3",
            credentials=credentials,
            cache_discovery=False,
        )
        return RestrictedGoogleDriveMetadataClient(service)


__all__ = [
    "DRIVE_METADATA_READONLY_SCOPE",
    "GoogleDriveClientFactory",
    "RestrictedGoogleDriveMetadataClient",
]
