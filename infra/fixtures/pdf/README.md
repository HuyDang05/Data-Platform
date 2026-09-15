# F002 synthetic PDF fixtures

This directory is the small, deterministic object set used by F002 unit, MinIO integration,
and acceptance scenarios. All files are synthetic. They contain no customer data, reusable
credentials, or extracted document content.

## Object-store layout

- Bucket: `f002-documents`
- Configured root: `documents/`
- Scope relative to the root: include `**`, then exclude `private/**` (deny wins)
- Registration request: `source-registration.json`
- Opaque read credential reference: `local://pdf-demo-readonly`

Local paths below `v1/` and `v2/` are uploaded verbatim beneath the bucket. For example,
`v1/reports/annual-report.pdf` becomes `documents/reports/annual-report.pdf`.

## Fixture inventory

| Relative object key | Expected role |
| --- | --- |
| `reports/annual-report.pdf` | Valid PDF; v2 changes bytes, title, and page count at the same path |
| `reports/multi-page.pdf` | Valid three-page PDF |
| `scans/scanned.pdf` | Valid one-page PDF without an extractable text stream |
| `secured/encrypted.pdf` | Password-protected PDF; discovery must not decrypt it |
| `broken/corrupted.pdf` | Truncated/malformed PDF candidate |
| `broken/fake.pdf` | `.pdf` extension with non-PDF bytes |
| `extensionless/document` | Valid PDF detected by header without a filename extension |
| `UPPERCASE.PDF` | Valid PDF with uppercase extension |
| `unicode/Tài liệu mẫu.pdf` | Valid PDF proving Unicode and spaces remain exact identity bytes |
| `duplicates/original.pdf` | Valid PDF used as the duplicate-content source |
| `duplicates/copy.pdf` | Byte-identical to `original.pdf`, but a distinct asset path |
| `notes/readme.txt` | In-scope non-PDF object that must be skipped |
| `private/excluded.pdf` | Valid PDF denied by scope and absent from asset/issue results |

`gold-metadata-v1.json` records exact local sizes/checksums plus the expected candidate,
validation, and scope outcomes. Provider facts such as ETag, VersionId, LastModified, and
ContentType are assigned while seeding MinIO and are deliberately not fixture identity.

## Reproducible source

Run the pinned project interpreter after `uv sync --frozen --all-groups`:

```bash
uv run --frozen python infra/fixtures/pdf/generate_fixtures.py
```

The generator uses only pinned `pypdf==6.18.1` and deterministic synthetic inputs. The encrypted
fixture uses the non-secret string `f002-fixture-only`; production/user credentials must never be
placed here. After regeneration, recompute and review `gold-metadata-v1.json` before committing.
