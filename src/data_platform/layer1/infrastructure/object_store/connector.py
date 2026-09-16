"""S3-compatible object store connector for Layer 1 operations."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any

import boto3  # type: ignore[import-untyped]
import botocore.config  # type: ignore[import-untyped]
from botocore.exceptions import (  # type: ignore[import-untyped]
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
    SSLError,
)

from data_platform.layer1.application.ports.connector import FileConnectionTestObservation
from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    DependencyUnavailableError,
    Layer1Error,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.domain.metadata import FileTechnicalObservation
from data_platform.layer1.domain.scope import FileDiscoveryScope
from data_platform.layer1.domain.source import FileCollectionConfiguration
from data_platform.shared.kernel.clock import Clock


class DirectObjectStoreConnector:
    """Direct S3-compatible adapter for connection testing and discovery."""

    def __init__(
        self,
        clock: Clock,
        *,
        max_connect_seconds: int = 5,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        if not 1 <= max_connect_seconds <= 5:
            raise ValueError("connect timeout must be within five seconds")
        self._clock = clock
        self._max_connect_seconds = max_connect_seconds
        self._client_factory = client_factory or boto3.client

    def _create_client(
        self,
        configuration: FileCollectionConfiguration,
        credential: ResolvedObjectStoreCredential,
        timeout_seconds: float,
    ) -> Any:
        config = botocore.config.Config(
            s3={"addressing_style": configuration.addressing_style.value},
            signature_version="s3v4",
            connect_timeout=timeout_seconds,
            read_timeout=timeout_seconds,
            retries={"max_attempts": 0},
        )
        return self._client_factory(
            "s3",
            endpoint_url=configuration.endpoint_origin,
            aws_access_key_id=credential.access_key_id,
            aws_secret_access_key=credential.secret_access_key,
            aws_session_token=credential.session_token,
            region_name=configuration.region or "us-east-1",
            config=config,
        )

    def test_connection(
        self,
        configuration: FileCollectionConfiguration,
        credential: ResolvedObjectStoreCredential,
        scope: FileDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> FileConnectionTestObservation:
        del scope
        remaining = (deadline_at - self._clock.now()).total_seconds()
        if remaining <= 0:
            raise DependencyUnavailableError("Connection test deadline was exceeded")
        connect_timeout = max(1.0, min(float(self._max_connect_seconds), remaining))

        try:
            client = self._create_client(configuration, credential, connect_timeout)
            client.head_bucket(Bucket=configuration.bucket)

            prefix = configuration.root_prefix or ""
            response = client.list_objects_v2(
                Bucket=configuration.bucket,
                Prefix=prefix,
                MaxKeys=1,
            )

            contents = response.get("Contents") or []
            if contents:
                first_key = contents[0]["Key"]
                client.head_object(Bucket=configuration.bucket, Key=first_key)
                read_verification = "VERIFIED_OBJECT"
            else:
                read_verification = "UNVERIFIED_EMPTY"

            return FileConnectionTestObservation(
                bucket=configuration.bucket,
                root_prefix=configuration.root_prefix,
                tested_at=self._clock.now(),
                read_verification=read_verification,
            )
        except Layer1Error:
            raise
        except ClientError as error:
            error_code = error.response.get("Error", {}).get("Code", "")
            status_code = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
            if error_code in {
                "InvalidAccessKeyId",
                "SignatureDoesNotMatch",
                "InvalidSecurityToken",
                "ExpiredToken",
                "UnauthorizedOperation",
                "AuthFailure",
            }:
                raise SourceAuthenticationError("Object-store authentication failed") from None
            if error_code in {"404", "NoSuchBucket", "NotFound"} or status_code == 404:
                raise ConfigurationError(
                    "Target object-store bucket does not exist",
                    details={"bucket": configuration.bucket},
                ) from None
            if error_code in {"403", "AccessDenied", "Forbidden"} or status_code == 403:
                raise SourcePermissionError("Access denied to object-store bucket") from None
            raise DependencyUnavailableError("Object-store request failed") from None
        except (EndpointConnectionError, ConnectTimeoutError, ReadTimeoutError, SSLError):
            raise DependencyUnavailableError("Object-store endpoint is unavailable") from None
        except Exception:
            raise DependencyUnavailableError("Object-store connection failed") from None

    def collect_metadata(
        self,
        configuration: FileCollectionConfiguration,
        credential: ResolvedObjectStoreCredential,
        scope: FileDiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> Sequence[FileTechnicalObservation]:
        raise NotImplementedError("collect_metadata will be implemented in Phase 5")
