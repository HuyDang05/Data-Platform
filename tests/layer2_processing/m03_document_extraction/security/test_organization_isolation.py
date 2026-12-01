import json
from pathlib import Path

import pytest

from data_platform.layer2_processing.m03_document_extraction.application import (
    NotFoundOrUnauthorized,
    ReadExtractionPage,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionPageV1,
)


@pytest.mark.security
def test_cross_organization_read_is_non_disclosing() -> None:
    root = Path("specs/l2-m03-document-extraction/contracts/examples")
    request = DocumentExtractionBatchReadRequestV1.model_validate(
        json.loads((root / "document-extraction-batch-read-request-v1.json").read_text())
    )
    page = DocumentExtractionPageV1.model_validate(
        json.loads((root / "document-extraction-page-v1.json").read_text())
    )
    foreign = request.model_copy(update={"organization_id": "foreign"})

    class Projection:
        def read_sealed_page(self, value: object) -> DocumentExtractionPageV1:
            return page

    with pytest.raises(NotFoundOrUnauthorized, match="unavailable"):
        ReadExtractionPage(Projection())(foreign)
