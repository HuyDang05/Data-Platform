from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeBatchResolveRequestV1,
)


def test_m04_raw_resolver_request_is_strict_and_tenant_bound() -> None:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=1),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="a" * 64,
    )
    request = RawEnvelopeBatchResolveRequestV1(
        organization_id="org-a",
        artifact=artifact,
    )
    assert request.consumer_module == "L2-M04"
    with pytest.raises(ValidationError):
        RawEnvelopeBatchResolveRequestV1.model_validate(
            {**request.model_dump(), "organization_id": "", "raw_body": "forbidden"}
        )
