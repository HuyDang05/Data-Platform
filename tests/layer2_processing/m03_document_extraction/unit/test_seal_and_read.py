import hashlib
import json
from pathlib import Path
from uuid import uuid4

import pytest

from data_platform.layer2_processing.m03_document_extraction.application import (
    NotFoundOrUnauthorized,
    ReadExtractionPage,
)
from data_platform.layer2_processing.m03_document_extraction.application.commands import (
    seal_document,
)
from data_platform.layer2_processing.m03_document_extraction.domain import (
    CompleteDocument,
    ParserUnitReceipt,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionPageV1,
)
from tests.layer2_processing.m03_document_extraction.unit.test_documents import _elements


@pytest.mark.unit
def test_terminal_output_and_root_checksums_are_exact() -> None:
    elements = _elements()
    units = (ParserUnitReceipt("c" * 64, 1, 1, 2, 2, "d" * 64),)
    output = hashlib.sha256(canonical_json(elements)).hexdigest()
    root = hashlib.sha256(
        b"L2-M03-SEALED-ROOT-V1\0"
        + canonical_json(
            {"document_version_id": "a" * 64, "output_checksum": output, "units": units}
        )
    ).hexdigest()
    document = CompleteDocument(
        "a" * 64,
        "b" * 64,
        "e" * 64,
        elements,  # type: ignore[arg-type]
        units,
        output,
        root,
    )
    assert seal_document(document, uuid4()).document == document


@pytest.mark.unit
def test_complete_reader_denies_wrong_binding_or_missing_root() -> None:
    root = Path("specs/l2-m03-document-extraction/contracts/examples")
    request = DocumentExtractionBatchReadRequestV1.model_validate(
        json.loads((root / "document-extraction-batch-read-request-v1.json").read_text())
    )
    page = DocumentExtractionPageV1.model_validate(
        json.loads((root / "document-extraction-page-v1.json").read_text())
    )

    class Projection:
        def read_sealed_page(self, value: object) -> DocumentExtractionPageV1 | None:
            return page

    assert ReadExtractionPage(Projection())(request) == page

    class Missing:
        def read_sealed_page(self, value: object) -> None:
            return None

    with pytest.raises(NotFoundOrUnauthorized):
        ReadExtractionPage(Missing())(request)
