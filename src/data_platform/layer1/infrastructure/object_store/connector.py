"""S3-compatible object store connector for Layer 1 operations."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import PurePosixPath
from tempfile import SpooledTemporaryFile
from typing import Any, BinaryIO, cast

import boto3  # type: ignore[import-untyped]
import botocore.config  # type: ignore[import-untyped]
from botocore.exceptions import (  # type: ignore[import-untyped]
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
    SSLError,
)

from data_platform.layer1.application.ports.connector import (
    FileConnectionTestObservation,
    FileDiscoveryIssue,
    FileDiscoveryScan,
)
from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    DependencyUnavailableError,
    DocumentationContextError,
    Layer1Error,
    Layer1V4ErrorCode,
    MetadataCollectionError,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.domain.metadata import (
    Checksum,
    ChecksumStatus,
    FileExternalIdentity,
    FileSourceProperties,
    FileTechnicalObservation,
    IssueCode,
    IssueSeverity,
    ValidationStatus,
)
from data_platform.layer1.domain.scope import CandidateType, FileDiscoveryScope
from data_platform.layer1.domain.source import FileCollectionConfiguration
from data_platform.layer1.infrastructure.object_store.pdf import inspect_pdf
from data_platform.shared.kernel.clock import Clock


class _PerFileFailure(Exception):
    def __init__(
        self,
        code: IssueCode,
        message: str,
        *,
        retryable: bool | None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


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
    ) -> FileDiscoveryScan:
        remaining = (deadline_at - self._clock.now()).total_seconds()
        if remaining <= 0:
            raise DependencyUnavailableError("Discovery deadline was exceeded")
        client = self._create_client(
            configuration,
            credential,
            max(1.0, min(float(self._max_connect_seconds), remaining)),
        )
        prefix = configuration.root_prefix
        request: dict[str, object] = {
            "Bucket": configuration.bucket,
            "Prefix": prefix,
            "MaxKeys": 1000,
        }
        seen_tokens: set[str] = set()
        objects: dict[str, dict[str, Any]] = {}
        while True:
            self._ensure_before_deadline(deadline_at)
            response = self._request(client.list_objects_v2, **request)
            for raw in response.get("Contents") or ():
                key = raw.get("Key")
                if not isinstance(key, str):
                    continue
                objects.setdefault(key, dict(raw))
            if not response.get("IsTruncated"):
                break
            token = response.get("NextContinuationToken")
            if not isinstance(token, str) or not token or token in seen_tokens:
                raise MetadataCollectionError("Object listing pagination was invalid")
            seen_tokens.add(token)
            request["ContinuationToken"] = token
        if len(objects) > 10_000:
            raise MetadataCollectionError("Object collection limit was exceeded")

        observations: list[FileTechnicalObservation] = []
        in_scope_count = 0
        skipped_non_pdf_count = 0
        warning_count = 0
        invalid_count = 0
        failed_item_count = 0
        present_relative_paths: set[str] = set()
        inconclusive_relative_paths: set[str] = set()
        issues: list[FileDiscoveryIssue] = []
        for key, listed in sorted(objects.items()):
            relative_path = self._relative_path(prefix, key)
            if relative_path is None or not scope.includes(relative_path, CandidateType.PDF):
                continue
            in_scope_count += 1
            present_relative_paths.add(relative_path)
            try:
                self._ensure_before_deadline(deadline_at)
                head = self._item_request(
                    client.head_object,
                    Bucket=configuration.bucket,
                    Key=key,
                )
                declared = head.get("ContentType")
                declared_media_type = str(declared) if declared else None
                extension = PurePosixPath(relative_path).suffix or None
                candidate = (extension or "").casefold() == ".pdf" or (
                    (declared_media_type or "").split(";", 1)[0].strip().casefold()
                    == "application/pdf"
                )
                if not candidate:
                    probe = self._item_request(
                        client.get_object,
                        Bucket=configuration.bucket,
                        Key=key,
                        Range="bytes=0-4",
                    )
                    body = probe["Body"]
                    try:
                        candidate = body.read(5) == b"%PDF-"
                    finally:
                        close = getattr(body, "close", None)
                        if callable(close):
                            close()
                if not candidate:
                    skipped_non_pdf_count += 1
                    issues.append(
                        FileDiscoveryIssue(
                            relative_path,
                            IssueCode.UNSUPPORTED_FILE_TYPE,
                            IssueSeverity.WARNING,
                            "Object is not a supported PDF candidate",
                            False,
                        )
                    )
                    continue
                get_args: dict[str, object] = {"Bucket": configuration.bucket, "Key": key}
                version_id = head.get("VersionId")
                etag = head.get("ETag") or listed.get("ETag")
                if version_id:
                    get_args["VersionId"] = version_id
                elif etag:
                    get_args["IfMatch"] = etag
                full = self._item_request(client.get_object, **get_args)
                body = full["Body"]
                digest = hashlib.sha256()
                size = 0
                with SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b") as stream:
                    try:
                        while True:
                            chunk = body.read(64 * 1024)
                            if not chunk:
                                break
                            size += len(chunk)
                            if size > 100 * 1024 * 1024:
                                raise _PerFileFailure(
                                    IssueCode.FILE_TOO_LARGE,
                                    "PDF object exceeds the supported size",
                                    retryable=False,
                                )
                            digest.update(chunk)
                            stream.write(chunk)
                            self._ensure_before_deadline(deadline_at)
                    finally:
                        close = getattr(body, "close", None)
                        if callable(close):
                            close()
                    expected_size = head.get("ContentLength")
                    if isinstance(expected_size, int) and size != expected_size:
                        raise _PerFileFailure(
                            IssueCode.OBJECT_CHANGED_DURING_SCAN,
                            "Object changed while it was being read",
                            retryable=True,
                        )
                    inspection = inspect_pdf(cast(BinaryIO, stream))
            except _PerFileFailure as error:
                inconclusive_relative_paths.add(relative_path)
                failed_item_count += 1
                issues.append(
                    FileDiscoveryIssue(
                        relative_path,
                        error.code,
                        IssueSeverity.ERROR,
                        error.message,
                        error.retryable,
                    )
                )
                continue
            except Layer1Error:
                raise
            except Exception:
                inconclusive_relative_paths.add(relative_path)
                failed_item_count += 1
                issues.append(
                    FileDiscoveryIssue(
                        relative_path,
                        IssueCode.FILE_READ_ERROR,
                        IssueSeverity.ERROR,
                        "Object could not be read during discovery",
                        None,
                    )
                )
                continue
            if inspection.validation_status is ValidationStatus.ENCRYPTED:
                warning_count += 1
                issues.append(
                    FileDiscoveryIssue(
                        relative_path,
                        IssueCode.ENCRYPTED_PDF,
                        IssueSeverity.WARNING,
                        "PDF is encrypted and was not decrypted",
                        False,
                    )
                )
            elif inspection.validation_status in {
                ValidationStatus.INVALID,
                ValidationStatus.CORRUPTED,
            }:
                invalid_count += 1
                code = (
                    IssueCode.INVALID_PDF
                    if inspection.validation_status is ValidationStatus.INVALID
                    else IssueCode.CORRUPTED_PDF
                )
                issues.append(
                    FileDiscoveryIssue(
                        relative_path,
                        code,
                        IssueSeverity.ERROR,
                        (
                            "Object does not contain a valid PDF structure"
                            if code is IssueCode.INVALID_PDF
                            else "PDF structure is corrupted"
                        ),
                        False,
                    )
                )
            elif inspection.validation_status is ValidationStatus.UNREADABLE:
                failed_item_count += 1
                issues.append(
                    FileDiscoveryIssue(
                        relative_path,
                        IssueCode.FILE_READ_ERROR,
                        IssueSeverity.ERROR,
                        "PDF structure could not be read safely",
                        None,
                    )
                )
            normalized_declared = (declared_media_type or "").split(";", 1)[0].strip().casefold()
            if normalized_declared not in {"", "application/octet-stream"} and (
                (normalized_declared == "application/pdf")
                != (inspection.detected_media_type == "application/pdf")
            ):
                warning_count += 1
                issues.append(
                    FileDiscoveryIssue(
                        relative_path,
                        IssueCode.MIME_MISMATCH,
                        IssueSeverity.WARNING,
                        "Declared media type does not match detected PDF structure",
                        False,
                    )
                )
            last_modified = head.get("LastModified") or listed.get("LastModified")
            if isinstance(last_modified, datetime) and last_modified.tzinfo is None:
                last_modified = last_modified.replace(tzinfo=UTC)
            observations.append(
                FileTechnicalObservation(
                    identity=FileExternalIdentity(relative_path),
                    display_name=PurePosixPath(relative_path).name,
                    extension=extension,
                    size_bytes=size,
                    declared_media_type=declared_media_type,
                    detected_media_type=inspection.detected_media_type,
                    checksum=Checksum(
                        status=ChecksumStatus.AVAILABLE,
                        algorithm="SHA-256",
                        value=digest.hexdigest(),
                    ),
                    validation_status=inspection.validation_status,
                    pdf=inspection.properties,
                    source_properties=FileSourceProperties(
                        last_modified=(
                            last_modified if isinstance(last_modified, datetime) else None
                        ),
                        etag=str(etag) if etag else None,
                        storage_version_id=str(version_id) if version_id else None,
                    ),
                )
            )
        return FileDiscoveryScan(
            observations=tuple(observations),
            examined_count=len(objects),
            in_scope_count=in_scope_count,
            skipped_non_pdf_count=skipped_non_pdf_count,
            warning_count=warning_count,
            invalid_count=invalid_count,
            failed_item_count=failed_item_count,
            present_relative_paths=frozenset(present_relative_paths),
            inconclusive_relative_paths=frozenset(inconclusive_relative_paths),
            issues=tuple(issues),
        )

    @staticmethod
    def _relative_path(prefix: str, key: str) -> str | None:
        if prefix:
            if not key.startswith(prefix):
                return None
            value = key[len(prefix) :]
        else:
            value = key
        if not value or value.endswith("/"):
            return None
        try:
            FileExternalIdentity(value)
        except ValueError:
            return None
        return value

    def get_object_bytes(
        self,
        configuration: FileCollectionConfiguration,
        credential: ResolvedObjectStoreCredential,
        object_key: str,
    ) -> bytes:
        client = self._create_client(configuration, credential, float(self._max_connect_seconds))
        try:
            response = self._item_request(
                client.get_object,
                Bucket=configuration.bucket,
                Key=object_key,
            )
        except _PerFileFailure as error:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CONTENT_REFERENCE_UNAVAILABLE,
                "Document content reference is unavailable",
            ) from error
        body = response["Body"]
        payload = body.read() if hasattr(body, "read") else bytes(body)
        return payload

    def _ensure_before_deadline(self, deadline_at: datetime) -> None:
        if self._clock.now() >= deadline_at:
            raise DependencyUnavailableError("Discovery deadline was exceeded")

    @staticmethod
    def _request(operation: Callable[..., Any], **kwargs: object) -> Any:
        try:
            return operation(**kwargs)
        except (EndpointConnectionError, ConnectTimeoutError, ReadTimeoutError, SSLError):
            raise DependencyUnavailableError("Object-store endpoint is unavailable") from None
        except ClientError:
            raise MetadataCollectionError("Object-store metadata collection failed") from None

    @staticmethod
    def _item_request(operation: Callable[..., Any], **kwargs: object) -> Any:
        """Translate one-object races without leaking provider error detail."""
        try:
            return operation(**kwargs)
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code", ""))
            status = int(error.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0) or 0)
            if code in {"404", "NoSuchKey", "NotFound"} or status == 404:
                raise _PerFileFailure(
                    IssueCode.FILE_DISAPPEARED_DURING_SCAN,
                    "Object disappeared during discovery",
                    retryable=True,
                ) from None
            if code in {"412", "PreconditionFailed"} or status == 412:
                raise _PerFileFailure(
                    IssueCode.OBJECT_CHANGED_DURING_SCAN,
                    "Object changed during discovery",
                    retryable=True,
                ) from None
            raise _PerFileFailure(
                IssueCode.FILE_READ_ERROR,
                "Object could not be read during discovery",
                retryable=status >= 500 or status == 0,
            ) from None
        except (EndpointConnectionError, ConnectTimeoutError, ReadTimeoutError, SSLError):
            raise _PerFileFailure(
                IssueCode.FILE_READ_ERROR,
                "Object could not be read during discovery",
                retryable=True,
            ) from None
        except (KeyError, OSError, ValueError, TypeError):
            raise _PerFileFailure(
                IssueCode.FILE_READ_ERROR,
                "Object could not be read during discovery",
                retryable=None,
            ) from None
