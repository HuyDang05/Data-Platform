"""Phase 5 structural PDF inspection tests."""

from __future__ import annotations

from io import BytesIO

import pytest
from pypdf import PdfWriter

from data_platform.layer1.domain.metadata import ValidationStatus
from data_platform.layer1.infrastructure.object_store import pdf as pdf_module
from data_platform.layer1.infrastructure.object_store.pdf import inspect_pdf


def _pdf(*, encrypted: bool = False) -> bytes:
    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_metadata({"/Title": "  Product Guide  ", "/Author": "Data Team"})
    if encrypted:
        writer.encrypt("owner-password")
    writer.write(stream)
    return stream.getvalue()


@pytest.mark.unit
def test_inspector_reads_only_structural_metadata_for_valid_pdf() -> None:
    result = inspect_pdf(BytesIO(_pdf()))

    assert result.validation_status is ValidationStatus.VALID
    assert result.detected_media_type == "application/pdf"
    assert result.properties.page_count == 1
    assert result.properties.title == "Product Guide"
    assert result.properties.author == "Data Team"
    assert result.properties.encrypted is False


@pytest.mark.unit
def test_inspector_does_not_decrypt_encrypted_pdf() -> None:
    result = inspect_pdf(BytesIO(_pdf(encrypted=True)))

    assert result.validation_status is ValidationStatus.ENCRYPTED
    assert result.properties.encrypted is True
    assert result.properties.page_count is None
    assert result.properties.title is None


@pytest.mark.unit
def test_encrypted_inspection_never_accesses_pages_metadata_or_decrypt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _EncryptedReader:
        is_encrypted = True

        @property
        def pages(self) -> object:
            raise AssertionError("page traversal must not occur")

        @property
        def metadata(self) -> object:
            raise AssertionError("metadata must not be read from encrypted PDF")

        def decrypt(self, _password: str) -> object:
            raise AssertionError("decrypt must not be called")

    monkeypatch.setattr(pdf_module, "PdfReader", lambda *_args, **_kwargs: _EncryptedReader())

    result = inspect_pdf(BytesIO(b"%PDF-1.7\nsynthetic"))

    assert result.validation_status is ValidationStatus.ENCRYPTED
    assert result.properties.page_count is None


@pytest.mark.unit
@pytest.mark.parametrize(
    ("content", "status"),
    [
        (b"not a PDF", ValidationStatus.INVALID),
        (b"%PDF-1.7\ntruncated", ValidationStatus.CORRUPTED),
    ],
)
def test_inspector_classifies_invalid_and_corrupted_streams(
    content: bytes, status: ValidationStatus
) -> None:
    assert inspect_pdf(BytesIO(content)).validation_status is status
