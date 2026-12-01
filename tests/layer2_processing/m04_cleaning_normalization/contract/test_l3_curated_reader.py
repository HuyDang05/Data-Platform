from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1.values import FieldState
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    CuratedOutputBindingV2,
    DocumentLocatorBindingV2,
    EvidenceReadRequestV1,
    FieldClassificationBindingV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchResolveRequestV2,
)

SHA = "a" * 64


def _ref(kind: str, *, organization_id: str = "org-1") -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M04",
        kind=kind,
        organization_id=organization_id,
        object_id=f"{kind}-1",
        version=1,
        schema_name=f"m04.{kind.lower()}",
        schema_version="2.0",
        checksum=SHA,
    )


@pytest.mark.contract
def test_l3_consumer_is_authorized_for_exact_batch_page_and_evidence_reads() -> None:
    batch_id = uuid4()
    resolve = NormalizationBatchResolveRequestV2(
        organization_id="org-1",
        consumer_module="L3-M01",
        batch_id=batch_id,
        batch_version=1,
        root_checksum=SHA,
    )
    page = NormalizationBatchReadRequestV2(
        organization_id=resolve.organization_id,
        consumer_module=resolve.consumer_module,
        batch_id=resolve.batch_id,
        batch_version=resolve.batch_version,
        root_checksum=resolve.root_checksum,
        page_size=500,
    )
    evidence = EvidenceReadRequestV1(
        organization_id="org-1", consumer_module="L3-M01", evidence_refs=(_ref("EVIDENCE"),)
    )
    assert page.root_checksum == SHA and evidence.consumer_module == "L3-M01"


@pytest.mark.contract
def test_curated_binding_pins_output_batch_classification_locator_and_asset() -> None:
    batch_id = uuid4()
    binding = CuratedOutputBindingV2(
        organization_id="org-1",
        output_id=SHA,
        output_version=1,
        output_checksum=SHA,
        batch_id=batch_id,
        batch_version=1,
        batch_root_checksum=SHA,
        source_asset_id="asset-1",
        field_classifications=(
            FieldClassificationBindingV2(
                canonical_path="customer.email",
                classification="RESTRICTED",
                classification_binding_ref=_ref("CLASSIFICATION"),
                evidence_refs=(_ref("EVIDENCE"),),
                field_checksum=SHA,
            ),
        ),
        document_locators=(
            DocumentLocatorBindingV2(
                document_element_id=uuid4(),
                source_asset_id="asset-1",
                citation_locator_ref=_ref("CITATION"),
                reading_order=1,
            ),
        ),
    )
    assert binding.batch_root_checksum == SHA
    assert binding.document_locators[0].source_asset_id == binding.source_asset_id

    with pytest.raises(ValidationError):
        CuratedOutputBindingV2.model_validate(
            {
                **binding.model_dump(),
                "field_classifications": [
                    {
                        **binding.field_classifications[0].model_dump(),
                        "classification_binding_ref": _ref(
                            "CLASSIFICATION", organization_id="org-2"
                        ),
                    }
                ],
            }
        )


@pytest.mark.contract
def test_m04_and_m01_share_the_exact_closed_seven_state_vocabulary() -> None:
    assert {state.value for state in FieldState} == {
        "VALID",
        "MISSING",
        "EXPLICIT_NULL",
        "EMPTY",
        "UNKNOWN",
        "INVALID",
        "REDACTED",
    }
