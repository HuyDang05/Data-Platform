import pytest
from pydantic import ValidationError

from data_platform.layer2.contracts.v2 import PublicationAcknowledgementV2
from data_platform.layer2.contracts.v3 import ArtifactReceiptV3


def test_v2_acknowledgement_cannot_validate_as_v3_receipt() -> None:
    assert PublicationAcknowledgementV2 is not ArtifactReceiptV3
    with pytest.raises(ValidationError):
        ArtifactReceiptV3.model_validate({"schema_version": "2.0"})
