# F004 documentation gold fixtures

Synthetic Layer 1 documents used to accept F004 Index Document and Retrieve Context.
They contain no real employee, customer, credential, or PII records.

Regenerate after `uv sync --frozen --all-groups`:

```bash
uv run --frozen python infra/fixtures/docs/generate_fixtures.py
```

The generator uses pinned `python-docx==1.2.0` and `pypdf==6.18.1` only. After regeneration,
review `gold-queries.json` checksums before committing.

## Inventory

| Path | Role | P1 use |
| --- | --- | --- |
| `data-dictionary-payroll.docx` | `DATA_DICTIONARY` | Fixture A — heading + `ERP_DB.public.tbl_24` field table (`ma_nv`, …) |
| `return-policy-sop.pdf` | `SOP` | Fixture B — three-page extractable text SOP; citations are PDF pages |
| `customer-360-srs.md` | `SRS` | Fixture C — Customer 360 headings and `customers`/`orders`/`returns` |
| `encrypted.pdf` | n/a | Fixture E1 — password-protected; expect `PARSE_BLOCKED`; password `f004-fixture-only` is non-secret |
| `prompt-injection.md` | `OTHER` | Fixture E2 — untrusted instruction text must be stored, never executed |
| `restricted.md` | `DATA_DICTIONARY` | Fixture E3 — relevant to `ma_nv` but unauthorized for gold query 6 |
| `gold-queries.json` | n/a | Checksums, expected locations, gold retrieval queries 1–6 |

OpenAPI Fixture D is P2 and is not generated here.

## SOP text encoding

PDF page operators use WinAnsi/Helvetica so `pypdf` can extract text without OCR. Gold query 2
keeps the Vietnamese string `điều kiện đổi trả` and a lexical fallback `Dieu kien doi tra` that
matches extractable PDF text. DOCX and Markdown fixtures keep Vietnamese Unicode.

## Seeding note

F004 indexes existing F002 Document Assets. Do not register a new source only to hold these
files. Later demo/seeder tasks attach these bytes to catalogued file assets.
