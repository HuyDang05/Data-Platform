"""Dependency-free AWS Signature V4 client for S3-compatible local/demo storage."""

from __future__ import annotations

import hashlib
import hmac
import io
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from typing import Any


class S3HttpError(RuntimeError):
    def __init__(self, status: int) -> None:
        super().__init__(f"S3 request failed with status {status}")
        self.response = {"ResponseMetadata": {"HTTPStatusCode": status}}


class HttpS3Client:
    def __init__(
        self,
        *,
        endpoint: str,
        access_key: str,
        secret_key: str,
        region: str,
        timeout_seconds: float = 10.0,
    ) -> None:
        parsed = urllib.parse.urlsplit(endpoint.rstrip("/"))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("S3 endpoint must be HTTP(S)")
        self.endpoint, self.host = endpoint.rstrip("/"), parsed.netloc
        self.access_key, self.secret_key, self.region = access_key, secret_key, region
        self.timeout_seconds = timeout_seconds

    def put_object(self, **kwargs: Any) -> dict[str, Any]:
        metadata = {
            f"x-amz-meta-{key.lower()}": value for key, value in kwargs.get("Metadata", {}).items()
        }
        self._request("PUT", kwargs["Bucket"], kwargs["Key"], body=kwargs["Body"], headers=metadata)
        return {}

    def get_object(self, **kwargs: Any) -> dict[str, Any]:
        body, _ = self._request("GET", kwargs["Bucket"], kwargs["Key"])
        return {"Body": io.BytesIO(body)}

    def head_object(self, **kwargs: Any) -> dict[str, Any]:
        _, headers = self._request("HEAD", kwargs["Bucket"], kwargs["Key"])
        metadata = {
            key.removeprefix("x-amz-meta-"): value
            for key, value in headers.items()
            if key.startswith("x-amz-meta-")
        }
        return {"ContentLength": int(headers.get("content-length", "0")), "Metadata": metadata}

    def delete_object(self, **kwargs: Any) -> dict[str, Any]:
        self._request("DELETE", kwargs["Bucket"], kwargs["Key"])
        return {}

    def list_objects_v2(self, **kwargs: Any) -> dict[str, Any]:
        query = {
            "list-type": "2",
            "prefix": kwargs.get("Prefix", ""),
            "max-keys": str(kwargs.get("MaxKeys", 1000)),
        }
        body, _ = self._request("GET", kwargs["Bucket"], "", query=query)
        if len(body) > 10_000_000:
            raise ValueError("S3 list response exceeds safety limit")
        root = ET.fromstring(body)  # noqa: S314  # nosec B314  # bounded; expat>=2.4.1 blocks entity expansion
        contents = []
        for node in root.findall("{*}Contents"):
            key, size = node.find("{*}Key"), node.find("{*}Size")
            if key is not None and size is not None:
                contents.append({"Key": key.text or "", "Size": int(size.text or "0")})
        return {"Contents": contents}

    def _request(
        self,
        method: str,
        bucket: str,
        key: str,
        *,
        body: bytes = b"",
        headers: dict[str, str] | None = None,
        query: dict[str, str] | None = None,
    ) -> tuple[bytes, dict[str, str]]:
        now = datetime.now(UTC)
        amz_date, date_stamp = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
        payload_hash = hashlib.sha256(body).hexdigest()
        path = f"/{urllib.parse.quote(bucket, safe='')}/{urllib.parse.quote(key, safe='/')}"
        canonical_query = urllib.parse.urlencode(
            sorted((query or {}).items()), quote_via=urllib.parse.quote
        )
        signed = {"host": self.host, "x-amz-content-sha256": payload_hash, "x-amz-date": amz_date}
        signed.update({name.lower(): value.strip() for name, value in (headers or {}).items()})
        signed_names = ";".join(sorted(signed))
        canonical_headers = "".join(f"{name}:{signed[name]}\n" for name in sorted(signed))
        canonical_request = "\n".join(
            [method, path, canonical_query, canonical_headers, signed_names, payload_hash]
        )
        scope = f"{date_stamp}/{self.region}/s3/aws4_request"
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode()).hexdigest(),
            ]
        )
        signature = hmac.new(
            self._signature_key(date_stamp), string_to_sign.encode(), hashlib.sha256
        ).hexdigest()
        authorization = (
            f"AWS4-HMAC-SHA256 Credential={self.access_key}/{scope}, "
            f"SignedHeaders={signed_names}, Signature={signature}"
        )
        url = f"{self.endpoint}{path}" + (f"?{canonical_query}" if canonical_query else "")
        request = urllib.request.Request(  # noqa: S310 - endpoint scheme validated in __init__
            url,
            data=body if method in {"PUT", "POST"} else None,
            headers={**signed, "Authorization": authorization},
            method=method,
        )
        try:
            with urllib.request.urlopen(  # noqa: S310  # nosec B310  # scheme validated in __init__
                request, timeout=self.timeout_seconds
            ) as response:
                return response.read(), {
                    key.lower(): value for key, value in response.headers.items()
                }
        except urllib.error.HTTPError as error:
            raise S3HttpError(error.code) from error

    def _signature_key(self, date_stamp: str) -> bytes:
        date_key = hmac.new(
            f"AWS4{self.secret_key}".encode(), date_stamp.encode(), hashlib.sha256
        ).digest()
        region_key = hmac.new(date_key, self.region.encode(), hashlib.sha256).digest()
        service_key = hmac.new(region_key, b"s3", hashlib.sha256).digest()
        return hmac.new(service_key, b"aws4_request", hashlib.sha256).digest()


__all__ = ["HttpS3Client", "S3HttpError"]
