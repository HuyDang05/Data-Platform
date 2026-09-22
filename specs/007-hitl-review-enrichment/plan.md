# Implementation Plan: F006 — HITL Review & Metadata Enrichment

**Branch**: `007-hitl-review-enrichment` | **Date**: 2026-09-22 | **Spec**:
[spec.md](./spec.md)

**Input**: Feature specification from `specs/007-hitl-review-enrichment/spec.md`

## Summary

F006 triển khai L1-M08 HITL Review: nhận AnnotationProposal/route F005, tạo ReviewTask
idempotent, cho steward claim và quyết định (approve / edit / reject / more-context), sinh
VerifiedAnnotation **mà không ghi đè proposal**, ghi audit+outbox cùng transaction, và phát
publish-eligibility cho F007 — không publish OpenMetadata.

Giải pháp: `/api/v6` schema `6.0`; HTTP đồng bộ + `If-Match` version; reviewer seed file;
`ReviewIntake` hook sau classify; outbox bảng `layer1_catalog`. Không runtime library mới,
không task v4, không SLA worker P1, không maker-checker hai người bắt buộc.

## Technical Context

**Language/Version**: CPython `3.12.11`.

**Primary Dependencies**: Giữ FastAPI `0.141.1`, Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
psycopg `[binary]` `3.3.5`, Alembic `1.19.2`, Celery `[redis]` `5.6.3`, redis-py `6.4.0`,
jsonschema `4.25.1`. **Không** thêm OpenMetadata SDK, UI framework, workflow engine, hay
IAM library.

**Storage**: Operational PostgreSQL `layer1_catalog` giữ ReviewTask, assignment history,
decision/vote, field corrections, verified annotations, outbox, publish-eligibility.
Redis không dùng cho decide. Proposal/claim F005 không bị UPDATE nội dung.

**Testing**: pytest `9.1.1`, pytest-cov `7.1.0`, jsonschema, Ruff, mypy, detect-secrets;
gold A–G; contract v1–v5 + task v1/v2/v3 regression và v6/events/eligibility; unit
state/eligibility/concurrency/stale; two-actor claim/decide; tenant concealment.

**Target Platform**: Linux container; local Linux hoặc Windows qua WSL2 + Docker Desktop;
modular monolith (API process; worker chỉ nếu demo bắt đầu từ classify F005).

**Project Type**: Python web service với operational catalog.

**Performance Goals**: Không production SLO. Walkthrough Fixture A dưới 10 phút. p95 HTTP
không phải gate P1.

**Constraints**: F006 không LLM, không retrieve/parse, không glossary CRUD, không
OpenMetadata, không ProcessingPlan, không auto-approve, không sửa proposal gốc. v1–v5 HTTP
và task v1–v3 unchanged. Shared timeout only. Quorum count=1 trên demo; model giữ count.

**Scale/Scope**: Bảy gold P1 (A–G); một tenant demo; bốn seed reviewers. Không HA, không
full UI, không overdue worker, không live ACL.

## Constitution Check

*GATE: đạt trước Phase 0 và được kiểm tra lại sau Phase 1.*

### Kiểm tra trước nghiên cứu

| Principle | Gate F006 | Result |
| --- | --- | --- |
| I. Modular Monolith | Review trong repo/image hiện có; không service mới | PASS |
| II. Boundary | FastAPI/SQLAlchemy ở api/infrastructure; state/eligibility ở domain | PASS |
| III. Cross-layer | Toàn bộ F006 thuộc Layer 1; F005/F004 qua port nội layer | PASS |
| IV. Data ownership | M08 tables trong `layer1_catalog`; không ghi catalog layer khác | PASS |
| V. Contract first | `/api/v6`, events, verified annotation, publish-eligibility trước code | PASS |
| VI. Handoff | Eligibility command cho F007; không `layer1.asset.published` | PASS |
| VII. Provenance | Proposal immutable; annotation versioned; fingerprints; no silent overwrite | PASS |
| VIII. Human-governed AI | Chỉ human decision tạo `VERIFIED`; cấm auto-approve | PASS |
| IX. Agent side effects | Automated intake không APPROVE; 0 tool LLM | PASS |
| X. Security/isolation | Tenant + domain seed + evidence ACL reuse; harden IAM defer | PASS |
| XI. Recoverability | Decide sync ngắn; outbox cùng commit; classify vẫn async F005 | PASS |
| XII. Testable | Gold A–G, concurrent ETag, contract regression | PASS |
| XIII. Observable | Shared correlation/audit; no raw restricted in logs | PASS |
| XIV. Spec-first/vertical | Specify → plan; demo steward edit purpose `tbl_24` | PASS |
| XV. Smallest slice | 0 runtime library mới; v6 only where v5 is closed | PASS |

Không có Constitution violation. Sync decide không vi phạm XI vì không phải long-running
workflow. SLA worker và maker-checker hai người là P2 có chủ đích, không phải lỗ gate.

### Kiểm tra lại sau thiết kế Phase 1

| Evidence | Result |
| --- | --- |
| [research.md](./research.md) khóa v6, sync decide, seed reviewers, outbox | PASS |
| [data-model.md](./data-model.md) M08 aggregates; không asset/proposal engine mới | PASS |
| [OpenAPI v6](./contracts/openapi.yaml), [events](./contracts/review-events.schema.json), [eligibility](./contracts/publish-eligibility.schema.json), [verified](./contracts/verified-annotation.schema.json) | PASS |
| [quickstart.md](./quickstart.md) Fixture A/G, cấm publish/LLM/retrieve | PASS |
| v1–v5 và task v1–v3 khóa regression | PASS |
| Safety nghiệp vụ P1; timeout/security/SLA programs defer | PASS |

## Project Structure

### Documentation (this feature)

```text
specs/007-hitl-review-enrichment/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── openapi.yaml
│   ├── review-events.schema.json
│   ├── publish-eligibility.schema.json
│   └── verified-annotation.schema.json
├── checklists/requirements.md
└── tasks.md                       # do $speckit-tasks tạo; không tạo ở bước plan
```

### Source Code (repository root)

```text
.
├── docs/version-matrix.md         # + F006 profiles (v6, review-policy, reviewers)
├── infra/fixtures/review/
│   ├── reviewers-f006-v1.json
│   ├── review-policy-f006-v1.json
│   ├── gold-expectations.json     # A–G
│   └── owners-retention-f006-v1.json
├── migrations/layer1/versions/
│   └── f006_0006_hitl_review.py
├── scripts/
│   ├── dev.py                     # f006-fixtures / f006-demo
│   └── verify_contracts.py        # + v6 / events / eligibility; v1–v5 regression
├── src/data_platform/
│   ├── bootstrap.py               # ReviewIntake + v6 routes
│   └── layer1/
│       ├── domain/
│       │   ├── review_task.py
│       │   ├── review_policy.py
│       │   ├── eligibility.py
│       │   ├── review_decision.py
│       │   └── review_states.py
│       ├── application/
│       │   ├── ports/
│       │   │   ├── review_store.py
│       │   │   ├── reviewer_directory.py
│       │   │   └── review_outbox.py
│       │   └── use_cases/
│       │       ├── ingest_review_task.py
│       │       ├── list_review_queue.py
│       │       ├── get_decision_package.py
│       │       ├── claim_review_task.py
│       │       ├── reassign_review_task.py
│       │       └── submit_review_decision.py
│       ├── contracts/v6/{common.py,review.py}
│       ├── infrastructure/
│       │   ├── review/{file_policy.py,file_directory.py}
│       │   └── db/{models.py,repository.py}  # M08 tables; list_verified_annotations reads them
│       ├── api/v6/{router.py,review.py}
│       └── application/use_cases/execute_classification.py  # hook ReviewIntake only
└── tests/
    ├── contract/                  # v6 + events + eligibility; v1–v5 regression
    ├── integration/layer1/
    ├── unit/layer1/               # states, eligibility, concurrency, stale, reasons
    └── e2e/                       # gold A/B/D/E/G; C/F conflict/stale
```

**Structure Decision**: Không tạo layer/service mới. F006 thêm module M08 trong Layer 1.
Domain không import FastAPI/SQLAlchemy. `bootstrap.py` lắp policy/directory/outbox.
Chỉ một điểm chạm F005: port `ReviewIntake` sau persist proposal.

## Complexity Tracking

Không có Constitution violation. `/api/v6` bắt buộc vì v5 đóng. Bảng verified mới bắt buộc
vì F005 `list_verified_annotations` đang rỗng — không tách service.

## Design Decisions

### Intake từ F005, không queue task mới

Classification terminal → `ReviewIntake`. Policy quyết định có tạo task (PENDING_REVIEW,
first-time, HIGH conflict, Restricted, NEEDS_MORE_CONTEXT). HTTP ingest idempotent cho
replay/fixture.

### Claim bắt buộc trước decide (P1)

Giảm race “hai approve chưa claim”. Claim và decide đều `If-Match`.

### Atomic unit of work

`submit_review_decision`: validate eligibility + freshness → insert decision/corrections/
annotations → audit → outbox (+ eligibility nếu approve) → bump task version. Failure
audit/outbox bắt buộc → rollback.

### Verification emphasis

Ưu tiên Fixture A (edit purpose), D (reject), E (no retrieve), F (stale), G (ETag).
Fixture H P2.
