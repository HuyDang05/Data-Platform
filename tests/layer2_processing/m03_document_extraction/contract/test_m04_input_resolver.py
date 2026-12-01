from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchResolveRequestV1,
)


def test_m04_document_resolver_request_is_strict_and_reference_only() -> None:
    request = DocumentExtractionBatchResolveRequestV1(
        organization_id="org-a",
        artifact=ImmutableArtifactReferenceV1(
            artifact_id=UUID(int=2),
            artifact_kind="DOCUMENT_EXTRACTION_BATCH",
            artifact_version=1,
            checksum_sha256="b" * 64,
        ),
    )
    assert "content" not in request.model_dump()
    with pytest.raises(ValidationError):
        DocumentExtractionBatchResolveRequestV1.model_validate(
            {**request.model_dump(), "consumer_module": "L2-M06"}
        )
