import json
from pathlib import Path

import pytest

from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionPageV1,
)
from tests.layer2_processing.fixtures.m03_document_extraction.m04_protocol_consumer import (
    consume_sealed_batch,
)


@pytest.mark.e2e
def test_m04_reads_only_sealed_root_and_preserves_citation_lineage() -> None:
    root = Path("specs/l2-m03-document-extraction/contracts/examples")
    reference = DocumentExtractionBatchReferenceV1.model_validate(
        json.loads((root / "document-extraction-batch-reference-v1.json").read_text())
    )
    page = DocumentExtractionPageV1.model_validate(
        json.loads((root / "document-extraction-page-v1.json").read_text())
    )

    class Reader:
        def read_page(self, request: object) -> DocumentExtractionPageV1:
            return page

    pages = consume_sealed_batch(reference, Reader())
    assert pages[0].elements[0].citation.raw_file_sha256 == page.document.raw_file_sha256
    assert pages[0].document.parser_name == "m03-strict-utf8"
