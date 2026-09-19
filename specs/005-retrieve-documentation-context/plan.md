# Implementation Plan: F004 — Retrieve Documentation Context

**Branch**: `main` (Spec Kit context: `005-retrieve-documentation-context`) | **Date**:
2026-09-19 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from
`specs/005-retrieve-documentation-context/spec.md`

## Summary

F004 triển khai L1-M06 như hai subflow độc lập trên catalog Layer 1 hiện có: **F004A Index
Document** parse/chunk/index FILE/DOCUMENT assets từ F002; **F004B Retrieve Context** tạo
`ContextPackage` có citation cho canonical DataAsset từ F001/F003. Feature trả evidence, không
phân loại ngữ nghĩa.

Giải pháp: `/api/v4` + queue task v2 cho `index_document`; retrieve đồng bộ; lexical index
PostgreSQL FTS; parser P1 = `pypdf` + `python-docx==1.2.0` + markdown walker. Semantic
embedding, OCR, P2 formats, timeout/security hardening và environment workstream bị defer.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: Giữ FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
`pypdf==6.18.1`; thêm `python-docx==1.2.0`. Không thêm Docling, Tika, LangChain, pgvector,
sentence-transformers, OCR hay LLM client trong slice P1.

**Storage**: Operational PostgreSQL `layer1_catalog` giữ DocumentVersion, chunks, FTS
vectors, IndexSnapshot, RetrievalRun và ContextPackage. Object store hiện có giữ file bytes.
Redis chỉ làm broker. Queue/database không giữ raw document payload.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, jsonschema, Ruff, mypy, detect-secrets;
gold DOCX/PDF/MD fixtures; contract v1/v2/v3 regression + v4/task-v2/ContextPackage;
parser/chunker unit tests; atomic publish integration; independent F004A/F004B E2E;
Hit@3/Precision@k eval script.

**Target Platform**: Linux container; local Linux hoặc Windows qua WSL2 + Docker Desktop; một
API process và một Celery worker trong modular monolith.

**Project Type**: Python web service với background worker và operational catalog.

**Performance Goals**: Không đặt production SLO. Index gold fixtures hoàn tất trong walkthrough
dưới 10 phút. Retrieval trên corpus đã index hướng tới trải nghiệm tương tác (spec p95 < 2s);
không phải gate hạ tầng của slice nếu kết quả đúng.

**Constraints**: P1 formats only (PDF text, DOCX, Markdown/TXT); no fabricated citations;
no classification; no LLM expansion/answer; lexical-only default; tenant filter before return;
reuse OperationRun state machine for index; retrieve is synchronous; task v1 unchanged;
v1/v2/v3 HTTP unchanged. PoC budgets: reuse F002 file size defaults; finite parse page/time
caps on indexing policy. Shared timeout/cancel only — no new retry matrix.

**Scale/Scope**: Ba gold documents P1, một exact-identifier target (`tbl_24` / `ma_nv`), một
process query, một no-result query, một ACL-negative. Một tenant demo; persistent invariants
vẫn tenant-scoped. Không HA, OCR production, vector DB, UI, OpenMetadata.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F004 | Result |
| --- | --- | --- |
| I. Modular Monolith | Parser/index trong repo/image hiện có; không tạo service | PASS |
| II. Boundary | pypdf/python-docx/FTS ở infrastructure; chunk/rank/citation ở domain | PASS |
| III. Cross-layer imports | Toàn bộ F004 thuộc Layer 1; object store sau port | PASS |
| IV. Data ownership | Layer 1 sở hữu `layer1_catalog` M06 tables; không ghi catalog layer khác | PASS |
| V. Contract first | `/api/v4`, task-v2, ContextPackage schema trước implementation | PASS |
| VI. Handoff | ContextPackage/Evidence là public contract cho F005; không proposal | PASS |
| VII. Provenance/version | Checksum, document version, snapshot, chunk fingerprint, no silent overwrite | PASS |
| VIII. Human-governed AI | Không LLM classify/answer; document text không thành instruction | PASS |
| IX. Agent side effects | Không autonomous agent; 0 tool invocation từ nội dung tài liệu | PASS |
| X. Security/isolation | Tenant + filter-before-return; harden IAM/TLS/OCR defer | PASS |
| XI. Recoverability | Index dùng shared async run; retrieve sync vì không phải long job | PASS |
| XII. Testable | Gold fixtures, citation resolve, no-result, ACL, eval metrics | PASS |
| XIII. Observable | Shared correlation; no raw chunk text in logs; no new telemetry backend | PASS |
| XIV. Spec-first/vertical | Specify → plan; independent index and retrieve outcomes | PASS |
| XV. Smallest slice | One new library, one migration, lexical FTS, v4 only where v3 is closed | PASS |

Không có Constitution violation hoặc ADR ngoại lệ bắt buộc. Retrieve đồng bộ được giải thích
ở research §6: không phải workflow dài.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa parser, chunker, FTS, v4/task-v2, sync retrieve | PASS |
| [data-model.md](./data-model.md) thêm M06 aggregates; không source/asset catalog mới | PASS |
| [OpenAPI v4](./contracts/openapi.yaml), [task v2](./contracts/operation-task-v2.schema.json), [ContextPackage](./contracts/context-package.schema.json) | PASS |
| [quickstart.md](./quickstart.md) hai subflow độc lập, gold queries, no-result, ACL | PASS |
| v1/v2/v3 và task-v1 được khóa bằng regression; F004 không sửa chúng | PASS |
| Security chỉ invariant trực tiếp (tenant, filter, untrusted text); hardening defer | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/005-retrieve-documentation-context/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   ├── operation-task-v2.schema.json
│   └── context-package.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── docs/version-matrix.md
├── infra/fixtures/docs/
│   ├── data-dictionary-payroll.docx
│   ├── return-policy-sop.pdf
│   ├── customer-360-srs.md
│   ├── encrypted.pdf
│   ├── prompt-injection.md
│   └── gold-queries.json
├── migrations/layer1/versions/
│   └── f004_0004_documentation_context.py
├── scripts/
│   ├── dev.py                     # f004-fixtures / f004-demo / f004-eval
│   └── verify_contracts.py        # + v4 / task-v2 / context-package
├── src/data_platform/
│   ├── bootstrap.py
│   └── layer1/
│       ├── domain/
│       │   ├── document_index.py  # DocumentVersion, snapshot, chunk identity, states
│       │   ├── chunking.py        # structure-aware chunker
│       │   ├── retrieval.py       # query expansion, fusion, min_score, diversity
│       │   ├── citation.py        # location discriminators, checksum verify
│       │   └── operation.py       # add INDEX_DOCUMENT
│       ├── application/
│       │   ├── ports/
│       │   │   ├── document_content.py
│       │   │   ├── document_parser.py
│       │   │   ├── document_index_store.py
│       │   │   └── embedding_index.py   # disabled adapter in P1
│       │   └── use_cases/
│       │       ├── start_index_document.py
│       │       ├── execute_index_document.py
│       │       └── retrieve_context.py
│       ├── contracts/v4/{common.py,index.py,context.py}
│       ├── infrastructure/
│       │   ├── parsers/{pdf.py,docx.py,markdown.py}
│       │   └── db/{models.py,repository.py}  # FTS + M06 tables
│       ├── api/v4/{router.py,index.py,context.py}
│       └── workers/index_document_task.py
└── tests/
    ├── contract/                  # v4 + task-v2 + context-package; v1–v3 regression
    ├── integration/layer1/        # parse fixtures, atomic publish, FTS
    ├── security/                  # tenant concealment, ACL filter, no log raw text
    ├── unit/layer1/               # chunk, expand, rank, citation, no-result
    └── e2e/                       # independent index and retrieve gold flows
```

**Structure Decision**: Không tạo layer/service mới. F004 thêm module M06 trong Layer 1.
Parser libraries chỉ nằm sau `DocumentParser`. Domain không import `pypdf`/`docx`/SQLAlchemy.
`bootstrap.py` lắp adapters, kể cả `embedding.disabled.v1`.

## Complexity Tracking

Không có Constitution violation. `/api/v4` là version bắt buộc vì v3 operation/result enums
đóng. Một migration M06 nhỏ hơn và đúng ownership hơn catalog/search engine riêng. Task v2
sibling giữ task v1 nguyên vẹn cho F001–F003.

## Design Decisions

### F004A rồi F004B, cùng contract

Index publish `IndexSnapshot` trước. Retrieve chỉ đọc snapshot `PUBLISHED` + chunk `ACTIVE`.
Plan/tasks có thể tách F004A/F004B; ContextPackage và citation dùng chung.

### v4 HTTP + task v2 + sync retrieve

Index: `POST /api/v4/documents/{asset_id}/index` → 202 + `OperationRun` `index_document` +
Celery `Layer1OperationTaskV2` (IDs/checksum/policy only).

Retrieve: `POST /api/v4/context/retrieve` đồng bộ, persist `RetrievalRun`/`ContextPackage`.

### Parser và chunker

PDF page text qua `pypdf` (pin hiện có). DOCX qua `python-docx==1.2.0`. Markdown/TXT first-party.
Chunker domain `chunker.structure-f004.v1`. Không Docling/Tika.

### Lexical-first index

PostgreSQL `simple` FTS + exact-term table. Semantic port disabled. ContextPackage ghi
`LEXICAL_ONLY` và warning. Fusion profile sẵn sàng cho adapter sau.

### Atomic snapshot

Publish trong một transaction. Reindex fail giữ last-known-good. Same checksum+policy reuse
artifacts; concurrent index → one effective run.

### Access and untrusted content

Filter chunks trước khi trả package. Cross-tenant not-found. Document text không điều khiển
policy/tool. Logs không chứa raw excerpt.

### Verification emphasis

Ưu tiên parser/chunk identity, citation resolve, exact `ma_nv`, no-result, idempotent reindex,
ACL filter, v1–v3 compatibility. Không thêm OAuth, load/HA, OCR, embedding evaluation hay
support runbook.
