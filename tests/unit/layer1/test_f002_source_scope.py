"""F002/US1 source configuration and scope business rules."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer1.contracts.v2.sources import PdfCollectionSourceCreate, SourceCreate
from data_platform.layer1.domain.scope import CandidateType, FileDiscoveryScope
from data_platform.layer1.domain.source import AddressingStyle, FileCollectionConfiguration
from integration.layer1.support import pdf_source_registration


@pytest.mark.unit
def test_pdf_contract_selects_discriminated_configuration_and_scope() -> None:
    request = SourceCreate.model_validate(pdf_source_registration()).root

    assert isinstance(request, PdfCollectionSourceCreate)
    assert request.configuration.configuration_kind == "S3_COMPATIBLE_PDF"
    assert request.scope.scope_kind == "FILE_PATH"


@pytest.mark.unit
def test_registration_values_canonicalize_root_and_apply_case_sensitive_deny_wins() -> None:
    request = cast(
        PdfCollectionSourceCreate,
        SourceCreate.model_validate(pdf_source_registration(root_prefix="documents")).root,
    )
    configuration = FileCollectionConfiguration.create(
        tenant_id="tenant-one",
        source_id=uuid4(),
        version_number=1,
        endpoint_origin=request.configuration.endpoint_origin,
        bucket=request.configuration.bucket,
        root_prefix=request.configuration.root_prefix,
        region=request.configuration.region,
        addressing_style=AddressingStyle(request.configuration.addressing_style),
        credential_ref=request.configuration.credential_ref,
        created_by="tester",
        created_at=datetime.now(UTC),
    )
    scope = FileDiscoveryScope.create(
        tenant_id="tenant-one",
        source_id=configuration.source_id,
        version_number=1,
        rules=tuple(rule.to_domain() for rule in request.scope.rules),
        created_by="tester",
        created_at=configuration.created_at,
    )

    assert configuration.root_prefix == "documents/"
    assert scope.includes("public/Guide.pdf", CandidateType.PDF)
    assert not scope.includes("private/Guide.pdf", CandidateType.PDF)
    assert not scope.includes("public/Guide.PDF", CandidateType.PDF)


@pytest.mark.unit
@pytest.mark.parametrize("secret_field", ["access_key", "secret_key", "password", "token"])
def test_plaintext_secret_fields_are_rejected(secret_field: str) -> None:
    document = pdf_source_registration()
    configuration = cast(dict[str, object], document["configuration"])
    configuration[secret_field] = "plaintext-canary"

    with pytest.raises(ValidationError):
        SourceCreate.model_validate(document)
