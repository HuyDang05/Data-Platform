"""Generate the deterministic, synthetic F002 PDF fixture corpus."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader, PdfWriter

FIXTURE_ROOT = Path(__file__).resolve().parent
V1_ROOT = FIXTURE_ROOT / "v1"
V2_ROOT = FIXTURE_ROOT / "v2"


def _pdf_bytes(*, page_count: int, title: str, author: str = "F002 Fixture") -> bytes:
    from io import BytesIO

    destination = BytesIO()
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=612, height=792)
    writer.add_metadata(
        {
            "/Title": title,
            "/Author": author,
            "/Creator": "F002 deterministic fixture generator",
            "/CreationDate": "D:20260915000000Z",
            "/ModDate": "D:20260915000000Z",
        }
    )
    writer.write(destination)
    return destination.getvalue()


def _encrypted_pdf_bytes() -> bytes:
    from io import BytesIO

    destination = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.add_metadata(
        {
            "/Title": "Encrypted Fixture",
            "/Author": "F002 Fixture",
            "/CreationDate": "D:20260915000000Z",
            "/ModDate": "D:20260915000000Z",
        }
    )
    writer.encrypt("f002-fixture-only", algorithm="RC4-40")
    writer.write(destination)
    return destination.getvalue()


def _write(root: Path, relative_path: str, content: bytes) -> None:
    destination = root / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)


def _generate_version_one() -> None:
    annual_report = _pdf_bytes(page_count=1, title="Annual Report 2025")
    duplicate = _pdf_bytes(page_count=1, title="Duplicate Content")

    _write(V1_ROOT, "reports/annual-report.pdf", annual_report)
    _write(V1_ROOT, "reports/multi-page.pdf", _pdf_bytes(page_count=3, title="Three Pages"))
    _write(V1_ROOT, "scans/scanned.pdf", _pdf_bytes(page_count=1, title="Scanned Page"))
    _write(V1_ROOT, "secured/encrypted.pdf", _encrypted_pdf_bytes())
    _write(
        V1_ROOT,
        "broken/corrupted.pdf",
        b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 9 0 R >>\nendobj\n%%EOF\n",
    )
    _write(V1_ROOT, "broken/fake.pdf", b"This is synthetic plain text, not a PDF.\n")
    _write(V1_ROOT, "extensionless/document", _pdf_bytes(page_count=1, title="No Extension"))
    _write(V1_ROOT, "UPPERCASE.PDF", _pdf_bytes(page_count=1, title="Uppercase Extension"))
    _write(
        V1_ROOT,
        "unicode/Tài liệu mẫu.pdf",
        _pdf_bytes(page_count=1, title="Unicode Path Fixture"),
    )
    _write(V1_ROOT, "duplicates/original.pdf", duplicate)
    _write(V1_ROOT, "duplicates/copy.pdf", duplicate)
    _write(V1_ROOT, "notes/readme.txt", b"Synthetic non-PDF fixture.\n")
    _write(V1_ROOT, "private/excluded.pdf", _pdf_bytes(page_count=1, title="Excluded"))


def _generate_version_two() -> None:
    for source in sorted(path for path in V1_ROOT.rglob("*") if path.is_file()):
        _write(V2_ROOT, source.relative_to(V1_ROOT).as_posix(), source.read_bytes())
    _write(
        V2_ROOT,
        "reports/annual-report.pdf",
        _pdf_bytes(page_count=2, title="Annual Report 2026"),
    )


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _verify_generated_fixtures() -> None:
    expected_pages = {
        "UPPERCASE.PDF": 1,
        "duplicates/copy.pdf": 1,
        "duplicates/original.pdf": 1,
        "extensionless/document": 1,
        "private/excluded.pdf": 1,
        "reports/annual-report.pdf": 1,
        "reports/multi-page.pdf": 3,
        "scans/scanned.pdf": 1,
        "unicode/Tài liệu mẫu.pdf": 1,
    }
    for relative_path, page_count in expected_pages.items():
        reader = PdfReader(V1_ROOT / relative_path, strict=False)
        _require(not reader.is_encrypted, f"unexpected encryption: {relative_path}")
        _require(len(reader.pages) == page_count, f"wrong page count: {relative_path}")

    encrypted = PdfReader(V1_ROOT / "secured/encrypted.pdf", strict=False)
    _require(encrypted.is_encrypted, "encrypted fixture is not encrypted")

    for relative_path in ("broken/corrupted.pdf", "broken/fake.pdf"):
        parse_failed = False
        try:
            invalid = PdfReader(V1_ROOT / relative_path, strict=False)
            len(invalid.pages)
        except Exception:
            parse_failed = True
        _require(parse_failed, f"invalid fixture unexpectedly parsed: {relative_path}")

    original = (V1_ROOT / "duplicates/original.pdf").read_bytes()
    duplicate = (V1_ROOT / "duplicates/copy.pdf").read_bytes()
    _require(original == duplicate, "duplicate-content fixtures differ")

    v1_changed_target = (V1_ROOT / "reports/annual-report.pdf").read_bytes()
    v2_changed_target = (V2_ROOT / "reports/annual-report.pdf").read_bytes()
    _require(v1_changed_target != v2_changed_target, "v2 changed target did not change")
    v2_reader = PdfReader(V2_ROOT / "reports/annual-report.pdf", strict=False)
    _require(len(v2_reader.pages) == 2, "v2 changed target must have two pages")


def main() -> None:
    _generate_version_one()
    _generate_version_two()
    _verify_generated_fixtures()


if __name__ == "__main__":
    main()
