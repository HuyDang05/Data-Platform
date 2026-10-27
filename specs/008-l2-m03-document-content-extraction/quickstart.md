# Quickstart Validation Guide — L2-M03 Document Content Extraction

This guide records the implemented local validation workflow. It does not claim live Drive,
production readiness, CP-L2-01 or CP-L2-02 completion.

## Implementation status (2026-10-27)

| Area | Status |
| --- | --- |
| PDF/DOCX/TXT contracts, routing, extraction, citations and checkpoints | IMPLEMENTED / PASS LOCAL |
| OCR, images, Google-native documents, CSV, SharePoint and S3 | DEFERRED / OUT OF MVP |
| Live Drive owner/consumer acceptance | LIVE PENDING |
| PostgreSQL online migration/persistence and real transport | ENVIRONMENT PENDING |
| Development content-addressed local store | IMPLEMENTED; FORBIDDEN IN PRODUCTION |
| Production content-store adapter | DECISION/IMPLEMENTATION PENDING |
| Global M03 runtime activation | CLOSED BY DESIGN |

## Prerequisites

- Python 3.12.11 and frozen dependencies including planned `pypdf==6.21.2` and
  `python-docx==1.2.0`.
- Disposable PostgreSQL and M03 content directory; the local store is not Layer 3.
- M01 command/status contracts and completed Layer 1 file-reader v2 with current authorization,
  modified time, mandatory MD5 and bounded chunks.
- For live acceptance: non-production Drive with reviewed uploaded PDF/DOCX/TXT and revocation/
  change controls. Never use shared/production data for destructive or malicious-file tests.

## 1. Validate contracts

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/contract/document_extraction -q --no-cov
.venv\Scripts\python.exe scripts/verify_contracts.py
```

Schemas/examples and Pydantic must agree; unknown versions/fields, partial roots, malformed
locators and body fields in orchestration fail. M04 reads only exact sealed roots.

## 2. Prove Layer 1 v2 convergence

```powershell
.venv\Scripts\python.exe -m pytest tests/layer1/contract/test_file_asset_reader_v2.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/contract/document_extraction/test_layer1_reader_compatibility.py -q --no-cov
```

Prove v1 regression, required immutable evidence, mutation failures, current-state revocation over
stale caller data, revoke/drift between chunks and cross-binding handle rejection. Stop if absent;
M03 must not bypass Layer 1.

## 3. Domain and architecture

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/unit/document_extraction -q --no-cov
.venv\Scripts\python.exe scripts/check_architecture.py
```

Golden identities, exact text, strict locators, checkpoint/fence guards pass. Domain/application
import no Google/parser/SQL/broker, Layer 1/M01/M04 internal, LLM or Layer 3 implementation.

## 4. Parser safety matrix

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/unit/document_extraction/test_pdf_parser.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/unit/document_extraction/test_docx_parser.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/unit/document_extraction/test_text_parser.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/security/document_extraction/test_malicious_files.py -q --no-cov
```

Cover valid/malformed/encrypted/amplified PDF; DOCX entry/path/ratio/XML/relationship attacks; TXT
UTF-8/BOM/invalid/binary; and prompt-like text remaining inert.

## 5. Migration and persistence

```powershell
.venv\Scripts\python.exe -m alembic -c alembic-layer2.ini upgrade head
.venv\Scripts\python.exe -m pytest tests/layer2/integration/document_extraction/test_migrations.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/integration/document_extraction/test_persistence.py -q --no-cov
```

Run the online Alembic command only with an explicitly reviewed disposable PostgreSQL URL. Without
one, record it as `ENVIRONMENT PENDING`; do not fall back to an unknown configured database.

Run from empty and `l2m02_0001`, then repeat. Expected head `l2m03_0001`, only `m03_*`, tenant/CAS/
immutability invariants, no body/secret in SQL and no cross-module writes/FKs.

## 6. Visibility and recovery

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/integration/document_extraction/test_content_visibility.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_01_m03_recovery.py -q --no-cov
```

Inject faults around range stage/seal, parser frame, unit stage/transaction, terminal seal, publish
and acknowledgement. Require private resumable work, one sealed effect, no duplicate element and
no visible partial. Deliver the same command 100 times; different digest under same ID quarantines.

## 7. Golden extraction/citations

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_01_m03_local.py -q --no-cov
```

Use Drive gold PDF/DOCX/TXT plus multi-page, heading, table and multiline fixtures. Prove exact
order/location, raw SHA-256, parser provenance, complete root, 100-run stability and append-only new
provider versions.

## 8. CP-L2-02 boundary

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_02_m03_boundary.py -q --no-cov
```

M04 retrieves only exact sealed artifacts, preserves citations/provenance and rejects wrong tenant/
checksum/manifest/asset/document/cursor. This is boundary evidence, not M04 correctness or a
CP-L2-02 PASS.

## 9. Live Drive acceptance

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/integration/document_extraction/test_drive_acceptance.py -q --no-cov
```

Prove exact PDF/DOCX/TXT scope, multi-range reads, post-publication change, between-chunk revoke,
restart, permission denial and timeout. A skip is `LIVE PENDING`, never PASS evidence.

## 10. Security, performance and repository gates

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/security/document_extraction -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/performance/document_extraction -q --no-cov
.venv\Scripts\python.exe -m ruff check src tests scripts migrations
.venv\Scripts\python.exe -m mypy src tests
.venv\Scripts\python.exe -m pytest --basetemp=.pytest-l2-m03-final -q
git diff --check
```

Prove tenant isolation, body/secret canaries, every byte/count/ratio/time bound, no half-unit after
parser death and 99% classified/sealed inside the deadline. Evidence records exact commit, lock,
database head, file/manifest/parser/policy versions, checksums, commands, coverage and skips.

On Windows hosts where the repository's shared `.tmp/pytest` directory has inherited ACL problems,
preserve the same test selection and use a fresh repository-local `--basetemp` plus `-o cache_dir=`.
Record both the original ACL failure and the successful rerun; never weaken tests or coverage.

## Activation and rollback

Production activation requires v2 owner contract, approved CP-L2-01 evidence and a production M03
content-store decision. Rollback stops new work, drains leases, preserves history and uses forward
correction. Never delete history, reset checkpoints, downgrade to reader v1 or unpin parsers.

Current state: activation prerequisites are not met. Rollback therefore means leaving registration
disabled; if a non-production module-local worker was enabled, stop new claims, drain/expire leases,
retain raw/unit/root/checkpoint history and deploy a forward correction before re-enabling.
