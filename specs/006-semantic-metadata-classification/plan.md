# Implementation Plan: F005 — Semantic Metadata Classification

**Branch**: `006-semantic-metadata-classification` | **Date**: 2026-09-20 | **Spec**:
[spec.md](./spec.md)

**Input**: Feature specification from
`specs/006-semantic-metadata-classification/spec.md`

## Summary

F005 triển khai L1-M07 Semantic Classifier: nhận canonical metadata + ContextPackage F004,
chạy rules → glossary snapshot → evidence theo claim → LLM khi policy cho phép, rồi tạo
`AnnotationProposal` (proposal, không `VERIFIED`) kèm confidence, conflict và routing cho
F006.

Giải pháp: `/api/v5` + queue task v3 `classify_asset`; first-party rules `rules-f005-v1`;
glossary snapshot read-only; consume F004 retrieve; LLM port default **disabled**, adapter
OpenAI-compatible qua **httpx đã pin**. Không LangChain, không glossary CRUD, không review
UI, không harden timeout/security program mới.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: Giữ FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
HTTPX `0.28.1`, jsonschema `4.25.1`. **Không** thêm LangChain, LangGraph, OpenAI SDK,
instructor, RapidFuzz, Drools, hay glossary service. Fuzzy match = stdlib `difflib`.

**Storage**: Operational PostgreSQL `layer1_catalog` giữ ClassificationRun, RuleSignal,
GlossaryCandidate, SemanticClaim, ConflictReport, SafetyDecision, route. Redis chỉ broker.
Queue/DB không giữ raw sample, full chunk, hay secret. Glossary snapshot JSON version hóa
trong repo/fixtures.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, jsonschema, Ruff, mypy, detect-secrets;
gold fixtures A–H; contract v1–v4 + task v1/v2 regression và v5/task-v3/proposal; unit
rule/match/confidence/conflict/routing; fake LLM adapter; tenant/prompt-injection;
idempotency concurrent.

**Target Platform**: Linux container; local Linux hoặc Windows qua WSL2 + Docker Desktop; một
API process và một Celery worker trong modular monolith.

**Project Type**: Python web service với background worker và operational catalog.

**Performance Goals**: Không production SLO. Gold classify (non-LLM) hoàn tất trong
walkthrough dưới 10 phút. Latency/token/cost ghi nhận cho eval, không phải gate P1 nếu kết
quả nghiệp vụ đúng.

**Constraints**: F005 không `VERIFIED`, không ReviewTask, không OpenMetadata, không gọi MCP
tool / REST business / raw DB ngoài input. Rules trước LLM. No-evidence cap 0.49. Verified
input immutable. Secret gate fail-closed. `FULL` mà LLM skip phải ghi degraded. v1–v4 HTTP
và task v1/v2 unchanged. Shared timeout/cancel only.

**Scale/Scope**: Tám gold fixtures (A–H); bốn mode; một tenant demo; glossary snapshot nhỏ
(HR/Payroll/Customer/Sales/Returns). Không HA, UI, live glossary, fine-tune.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F005 | Result |
| --- | --- | --- |
| I. Modular Monolith | Classifier trong repo/image hiện có; không service mới | PASS |
| II. Boundary | httpx/Celery/SQLAlchemy ở infrastructure; rules/confidence/conflict ở domain | PASS |
| III. Cross-layer | Toàn bộ F005 thuộc Layer 1; F004 retrieve qua use case/port nội layer | PASS |
| IV. Data ownership | M07 tables trong `layer1_catalog`; không ghi catalog layer khác | PASS |
| V. Contract first | `/api/v5`, task-v3, AnnotationProposal schema trước code | PASS |
| VI. Handoff | Proposal/route là public contract cho F006; ContextPackage chỉ consume | PASS |
| VII. Provenance | Fingerprint, component versions, no silent overwrite, no fake citation | PASS |
| VIII. Human-governed AI | LLM chỉ proposal; cấm `VERIFIED`; HITL = route F006 | PASS |
| IX. Agent side effects | LLM allowlist rỗng: 0 tool | PASS |
| X. Security/isolation | Secret/PII gate + tenant; harden IAM/TLS/residency defer | PASS |
| XI. Recoverability | Classify dùng shared async run; không long work trong POST | PASS |
| XII. Testable | Gold A–H, bốn mode, fake LLM, contract regression | PASS |
| XIII. Observable | Shared correlation; no raw prompt/sample in logs; no new backend | PASS |
| XIV. Spec-first/vertical | Specify → plan; demo `tbl_24` proposal | PASS |
| XV. Smallest slice | 0 runtime library mới; v5 only where v4 is closed | PASS |

Không có Constitution violation. LLM default disabled không phải ADR: FULL vẫn có fake adapter
và fallback non-LLM.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa v5, task v3, rules, glossary snapshot, LLM port | PASS |
| [data-model.md](./data-model.md) M07 aggregates; không asset/context/run engine mới | PASS |
| [OpenAPI v5](./contracts/openapi.yaml), [task v3](./contracts/operation-task-v3.schema.json), [proposal](./contracts/annotation-proposal.schema.json) | PASS |
| [quickstart.md](./quickstart.md) bốn mode, Fixture A/F/G/H, cấm VERIFIED | PASS |
| v1–v4 và task v1/v2 khóa regression | PASS |
| Safety nghiệp vụ P1; timeout/security programs defer | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/006-semantic-metadata-classification/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   ├── operation-task-v3.schema.json
│   └── annotation-proposal.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── docs/version-matrix.md         # + F005 profiles (v5, task v3, rules, glossary, LLM)
├── infra/fixtures/classification/
│   ├── glossary-f005-v1.json
│   ├── gold-assets.json           # tbl_24, customers, orders, POST /returns, MCP tool
│   ├── gold-expectations.json     # A–H expected claims/routes
│   └── prompt-injection-chunk.json
├── migrations/layer1/versions/
│   └── f005_0005_semantic_classification.py
├── scripts/
│   ├── dev.py                     # f005-fixtures / f005-demo / f005-eval
│   └── verify_contracts.py        # + v5 / task-v3 / proposal; v1–v4 regression
├── src/data_platform/
│   ├── bootstrap.py
│   └── layer1/
│       ├── domain/
│       │   ├── classification.py  # run, mode, stage, fingerprint
│       │   ├── rules.py           # deterministic RuleSignals
│       │   ├── glossary.py        # closed-taxonomy match
│       │   ├── confidence.py
│       │   ├── conflict.py
│       │   ├── routing.py
│       │   ├── safety.py          # secret/PII gate
│       │   └── operation.py       # + CLASSIFY_ASSET
│       ├── application/
│       │   ├── ports/
│       │   │   ├── glossary_snapshot.py
│       │   │   ├── llm_classifier.py
│       │   │   └── classification_store.py
│       │   └── use_cases/
│       │       ├── start_classification.py
│       │       ├── execute_classification.py
│       │       └── get_classification.py
│       ├── contracts/v5/{common.py,classification.py}
│       ├── infrastructure/
│       │   ├── glossary/file_snapshot.py
│       │   ├── llm/{disabled.py,fake.py,openai_compatible.py}
│       │   └── db/{models.py,repository.py}  # M07 tables
│       ├── api/v5/{router.py,classification.py}
│       └── workers/classify_asset_task.py
└── tests/
    ├── contract/                  # v5 + task-v3 + proposal; v1–v4 regression
    ├── integration/layer1/
    ├── security/                  # secret not in log/prompt, tenant, injection
    ├── unit/layer1/               # rules, glossary, confidence, conflict, routing
    └── e2e/                       # gold A/B/F/G/H; modes; no VERIFIED
```

**Structure Decision**: Không tạo layer/service mới. F005 thêm module M07 trong Layer 1.
LLM/httpx chỉ sau `LlmClassifier`. Domain không import FastAPI/SQLAlchemy/httpx.
`bootstrap.py` lắp `llm.disabled.v1` mặc định.

## Complexity Tracking

Không có Constitution violation. `/api/v5` bắt buộc vì v4 đóng. Task v3 sibling giữ v1/v2.
ClassificationRun stage tách khỏi OperationRun để không phá shared state machine.

## Design Decisions

### Pipeline cố định, mode cắt stage

Mọi run: validate input → rules. `RULE_GLOSSARY`+ thêm match. `RULE_GLOSSARY_CONTEXT`+ thêm
ContextPackage. `FULL` thêm LLM nếu gate pass. Mode khai `FULL` nhưng LLM skip →
`degraded_execution=true`, không báo FULL nguyên vẹn.

### v5 HTTP + task v3 + async classify

`POST /api/v5/assets/{asset_id}/classifications` → 202 + OperationRun `classify_asset` +
Celery task v3 (IDs only). GET run/proposal đồng bộ. Cancel dùng shared cancel.

### Glossary snapshot, không service

`infra/fixtures/classification/glossary-f005-v1.json` là nguồn P1. Unmapped term không tạo
row glossary.

### LLM optional

Tests/gold dùng fake. Cloud chỉ khi settings pin model + policy. Repair 1 lần. Fallback giữ
RuleSignals.

### Verification emphasis

Ưu tiên Fixture A (context cứu tên bảng), F (verified không overwrite), G (cap 0.49),
H (secret block LLM), bốn mode ablation, 0 VERIFIED, v1–v4 compatibility. Không OAuth,
load/HA, eval dashboard, support runbook.
