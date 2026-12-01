"""Tenant-authorized exact semantic batch, page and artifact facade.

The durable store keeps these contracts as their JSON body (only a few
internal types are rehydrated on read), so every value is validated back into
its exact public contract here before any binding check.
"""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel

from data_platform.layer2_processing.m06_semantic_enrichment.application.queries.read_semantics import (
    ReadSemantics,
)

from .batches import (
    ExactSemanticArtifactRefV1,
    SemanticArtifactLookupRequestV1,
    SemanticArtifactReadRequestV1,
    SemanticArtifactReadResponseV1,
    SemanticBatchPageV1,
    SemanticBatchReadRequestV1,
    SemanticBatchReferenceV1,
)


def _as[ModelT: BaseModel](model: type[ModelT], value: Any) -> ModelT | None:
    if value is None or isinstance(value, model):
        return value
    if isinstance(value, dict):
        try:
            return model.model_validate(value)
        except ValueError:
            return None
    return None


class SemanticBatchReader:
    def __init__(self, queries: ReadSemantics) -> None:
        self._queries = queries

    def resolve(self, request: SemanticBatchReadRequestV1) -> SemanticBatchReferenceV1:
        value = _as(
            SemanticBatchReferenceV1,
            self._queries.get("batches", request.organization_id, request.batch_id),
        )
        if value is None:
            raise ValueError("semantic batch not found")
        if (
            value.organization_id != request.organization_id
            or value.version != request.batch_version
            or value.collection_root != request.collection_root
        ):
            raise ValueError("semantic batch binding mismatch")
        return value

    def read_page(self, request: SemanticBatchReadRequestV1) -> SemanticBatchPageV1:
        self.resolve(request)
        identity = (
            f"{request.batch_id}:{request.batch_version}:{request.view}:{request.page_number}"
        )
        value = _as(
            SemanticBatchPageV1,
            self._queries.get("batch_pages", request.organization_id, identity),
        )
        if value is None:
            raise ValueError("semantic batch page not found")
        if (
            value.organization_id != request.organization_id
            or value.view != request.view
            or len(value.items) > request.page_size
        ):
            raise ValueError("semantic page binding mismatch")
        return value

    def read_artifact(
        self, request: SemanticArtifactReadRequestV1
    ) -> SemanticArtifactReadResponseV1:
        reference = request.reference
        if reference.organization_id != request.organization_id:
            raise PermissionError("semantic artifact organization mismatch")
        value = _as(
            SemanticArtifactReadResponseV1,
            self._queries.get("artifacts", request.organization_id, reference.artifact_id),
        )
        if value is None:
            raise ValueError("semantic artifact not found")
        if value.reference != reference:
            raise ValueError("semantic artifact binding mismatch")
        return value

    def lookup_artifact(
        self, request: SemanticArtifactLookupRequestV1
    ) -> SemanticArtifactReadResponseV1:
        """ACCEPTED artifact by exact identity and checksum (Layer 3 materialization)."""
        value = _as(
            SemanticArtifactReadResponseV1,
            self._queries.get("artifacts", request.organization_id, request.artifact_id),
        )
        if value is None:
            raise ValueError("semantic artifact not found")
        reference = value.reference
        if (
            reference.organization_id != request.organization_id
            or reference.artifact_id != request.artifact_id
            or reference.checksum != request.checksum
        ):
            raise ValueError("semantic artifact binding mismatch")
        if reference.disposition != "ACCEPTED":
            raise ValueError("semantic artifact is not accepted")
        return value

    def lookup_artifacts(
        self, organization_id: str, requests: Sequence[SemanticArtifactLookupRequestV1]
    ) -> dict[str, SemanticArtifactReadResponseV1 | str]:
        """``lookup_artifact`` for many artifacts in one bulk read (Layer 3 bundles).

        Every request is checked exactly like the single lookup; a request that would raise
        there maps to its safe error text instead, so one bad artifact never hides the rest.
        """
        if any(item.organization_id != organization_id for item in requests):
            raise PermissionError("semantic artifact organization mismatch")
        found = self._queries.get_many(
            "artifacts", organization_id, tuple(dict.fromkeys(r.artifact_id for r in requests))
        )
        result: dict[str, SemanticArtifactReadResponseV1 | str] = {}
        for request in requests:
            value = _as(SemanticArtifactReadResponseV1, found.get(request.artifact_id))
            if value is None:
                result[request.artifact_id] = "semantic artifact not found"
                continue
            reference = value.reference
            if (
                reference.organization_id != request.organization_id
                or reference.artifact_id != request.artifact_id
                or reference.checksum != request.checksum
            ):
                result[request.artifact_id] = "semantic artifact binding mismatch"
            elif reference.disposition != "ACCEPTED":
                result[request.artifact_id] = "semantic artifact is not accepted"
            else:
                result[request.artifact_id] = value
        return result

    def read_artifacts(
        self, organization_id: str, references: Sequence[ExactSemanticArtifactRefV1]
    ) -> tuple[SemanticArtifactReadResponseV1, ...]:
        """Exact bodies of many references in one bulk read, in the order asked."""
        if any(item.organization_id != organization_id for item in references):
            raise PermissionError("semantic artifact organization mismatch")
        found = self._queries.get_many(
            "artifacts", organization_id, tuple(item.artifact_id for item in references)
        )
        result: list[SemanticArtifactReadResponseV1] = []
        for reference in references:
            value = _as(SemanticArtifactReadResponseV1, found.get(reference.artifact_id))
            if value is None:
                raise ValueError("semantic artifact not found")
            if value.reference != reference:
                raise ValueError("semantic artifact binding mismatch")
            result.append(value)
        return tuple(result)

    def read_payloads(
        self, organization_id: str, payload_checksums: Sequence[str]
    ) -> dict[str, Any]:
        """Small derived values (``{"value": ...}``) bound by their checksum."""
        found = self._queries.get_many("payloads", organization_id, tuple(payload_checksums))
        return {
            key: value.get("value") if isinstance(value, dict) else value
            for key, value in found.items()
        }


__all__ = ["SemanticBatchReader"]
