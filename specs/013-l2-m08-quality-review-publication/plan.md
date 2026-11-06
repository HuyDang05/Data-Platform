# Implementation Plan: L2-M08 — Quality Validation & Review Workflow

**Branch**: `013-l2-m08-quality-review-publication` | **Date**: 2026-11-06 | **Spec**: [spec.md](spec.md)

## Summary

Xây L2-M08 theo ba capability độc lập nhưng liên kết bằng exact refs: deterministic quality gate,
durable review/owner-effect workflow và accepted-view final publication. Review intake chạy ngoài
final node để tránh deadlock; owner mutations luôn qua versioned public bridge; final visibility chỉ
được cấp sau V3 exact receipts và M08 manifest head CAS. Existing publication V2 được giữ nguyên cho
intermediate staging.

## Constitution check — pre-design

- [x] Một owner L2-M08; shared publication là infrastructure bridge, không là module thứ chín
- [x] Review bridge V2, quality/manifest V1 và publication V3 precede implementation
- [x] Domain/application framework-free; pure formula/state machines in domain
- [x] M01/M05/M06/M07/L5/shared publication chỉ giao tiếp qua public contracts/ports
- [x] M08 state/migration dùng `m08_*`; owner payload/state không bị M08 ghi trực tiếp
- [x] Tenant/auth/ACL/revoke, idempotency/fence/retry/audit và safe payload được thiết kế
- [x] Unit/contract/PostgreSQL/encrypted-store/security/performance/evidence gates tách rõ

**Gate result**: PASS. Không có waiver hoặc unresolved clarification.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; FastAPI 0.141.1; SQLAlchemy 2.0.52;
Alembic 1.19.2; Celery 5.6.3/Redis 6.4 transport; psycopg 3.3.5; cryptography 50.0.2. Không thêm
dependency mới cho deterministic M08 core; critic dùng existing structured-model port/adapter.

**Storage/migration namespace**: PostgreSQL schema `layer2_processing`, single Layer 2 Alembic
lineage, next owner revision `l2m08_0001_quality_review_publication` after current heads. Tables
prefix `m08_`; shared V2 publication tables remain unchanged. Encrypted object/catalog bridge is
reused for production-like V3 adapter.

**External systems**: M01 generation/wait/completion public API; M05/M06/M07 owner bridge V2;
trusted Layer 5 management v2; shared final publication V3; optional bounded critic adapter. Broker,
cache and process memory are never authority.

**Performance budgets**: status P95≤500ms/P99≤1000ms at 100 concurrent on 8vCPU/16GiB; recovery
≤5m and committed RPO=0; receipt pages >500 entries, reconcile ≤20 intents/30s; publication deadline
15m/3 attempts-cycle; lease 15m/due 72h; ≥2.5x scale 1→4 only on independent workload; coverage ≥85%.

**Compatibility strategy**: retain strict review V1 and publication V2; introduce owner bridge V2,
quality/review-task/manifest/event V1, final publication V3 and management API v2. Capability gates
select versions; unsupported major/unknown fields reject. No in-place wire semantic changes.

## Concrete structure

```text
src/data_platform/layer2/
├── contracts/v3/publication.py
├── quality_review/
│   ├── domain/{quality,reviews,effects,wait_sets,manifests,publication,lifecycle}.py
│   ├── application/{commands,queries}/
│   ├── ports/{persistence,producers,owners,workflow,publication,critic,security,messaging,runtime}.py
│   ├── public/v1/{quality,reviews,manifests,events,readers}.py
│   ├── public/v2/review_bridge.py
│   ├── infrastructure/{db,messaging,adapters,critic}/
│   ├── workers/
│   └── composition.py
└── publication/infrastructure/final_publication_v3.py

migrations/layer2/versions/l2m08_0001_quality_review_publication.py
tests/layer2/{unit,contract,integration,security,performance}/quality_review/
tests/layer2/integration/publication/
tests/layer2/e2e/checkpoints/test_cp_l2_04_quality_publication.py
tests/layer5/{contract,integration}/
integration/layer2/evidence/
```

M01, M05, M06, M07 và L5 chỉ nhận additive/versioned bridge deltas. Business rules không đặt trong
workers, routers, repositories hoặc shared publication package.

## Design artifacts

- [research.md](research.md): 13 resolved decisions and rejected alternatives
- [data-model.md](data-model.md): aggregates, ownership, relationships and transactions
- [contracts/](contracts/): DRAFT machine-readable quality/review/manifest/publication/event boundaries
- [quickstart.md](quickstart.md): reproducible future validation guide
- [traceability.md](traceability.md): 18 BR, 14 AC, 20 T08, 16 QR, 24 NFR mapping

## Delivery sequence

1. **Contracts/compatibility**: freeze schemas/examples and runtime parity for quality, task, owner
   bridge V2, manifest, V3 receipts, events and management v2. Keep V1/V2 fixtures green.
2. **Deterministic quality domain**: rule/bundle/result/report/adjudication, QR-001..016, QUALITY-1,
   denominator/gate order and critic finding validator. Gate T08-01..04/19/20.
3. **Review domain/application**: intake, task/lease/decision/effect/wait set, patch allowlist,
   idempotency and root-lineage rework requests.
4. **Owner/workflow bridges**: M01 wait-set/reevaluation/rework/completion; M05/M06/M07 outcome V2,
   query-by-outcome and exact receipts. Gate early-review no-deadlock and lost-receipt recovery.
5. **M08 persistence**: additive migration/models/UoW/repositories, DB clock, CAS/uniqueness,
   inbox/outbox/audit. Gate fresh/current migration and real PostgreSQL concurrency/RPO tests.
6. **Manifest domain/application**: accepted view, applicability/partial closure, deterministic roots/
   key, head/correction/revoke/retention pins.
7. **Publication V3 bridge**: encrypted adapter with plaintext verification, same-key reconcile,
   exact receipt equality and environment labels; external calls outside DB transactions.
8. **Workers/composition/API**: independent intake/evaluation/effect/publication routes, capability
   readiness and management v2 projections; keep UI outside M08.
9. **Verification/evidence**: unit/contract/architecture/integration/security/recovery/performance/E2E;
   record exact commit/environment/fixtures/commands. Checkpoint status changes only from evidence.

## Key application/transaction design

- Intake UoW: inbox + requirement/task + wait-set delta + outbox.
- Decision UoW: duplicate lookup → task CAS/lease/auth → decision + pending effect + outbox.
- Receipt UoW: exact receipt validation → effect + wait-set + reevaluation event.
- Evaluation UoW: immutable results/report + quality blockers + evaluated event.
- Publication: DRAFT intent → external V3 → exact receipt verification → final DB transaction for
  generation/cancel/head, receipts, PUBLISHED/supersession, audit/outbox/completion.
- Recovery preserves semantic identities; integrity failures quarantine, uncertainty queries existing
  outcome/publication keys.

## Contract and integration decisions

- Existing `ReviewOutcomeV1.ACCEPT` remains. Human `APPROVE` maps through capability-gated adapter;
  final workflow requires stronger V2 bindings.
- V3 belongs shared contracts/bridge; M08 owns manifest and publication decision.
- M01 resolves exact manifest/completion refs, never a `completed_modules` flag.
- Layer 5 trusted backend principal is authoritative; HTTP 202 is not applied.
- `DEVELOPMENT`, `PRODUCTION_LIKE`, `LAYER3` evidence are reported separately.

## Constitution check — post-design

- [x] Domain tree preserves dependency direction and one owner per mutable aggregate
- [x] Cross-module deltas are versioned/additive with compatibility and blocking gates
- [x] Migration/state ownership is `m08_*`; no owner table or Layer 3 index write
- [x] Exact binding, tenant/access/revoke, CAS/idempotency/recovery and audit block release
- [x] Decision, effect, quality PASS, manifest PUBLISHED and serving-ready remain distinct
- [x] Fake/development, production-like and future Layer 3 evidence remain distinct
- [x] Deferred OCR/retrieval/full-SLO work cannot support completion claims

**Post-design gate result**: PASS. Không còn planning clarification; không cần waiver.

## Risks and rollback

| Risk | Control | Rollback / containment |
| --- | --- | --- |
| V1 `ACCEPT` vs human `APPROVE` | V2 bridge + mapper/capability | Disable final route; retain V1 intermediate compatibility |
| Early review deadlock | independent intake + typed blockers | Pause affected scope; never bypass gate |
| Concurrent/stale decisions | DB clock, CAS, unique accepted target | Stored result/conflict; no mutation |
| Weak/lost owner receipt | exact V2 receipt + query-by-outcome | Keep blocker pending; escalate stale failure |
| Critic authority creep | proposal validator and budgets | Disable critic; rule-only/human path |
| V2 mistaken final | V3 type/environment/contract gates | Block PUBLISHED/completion |
| Receipt integrity mismatch | exact equality + quarantine | FAILED_COMMIT; evidence-backed correction |
| Crash around external commit | intent/stable key/reconcile/outbox | Resume same key; no duplicate |
| Correction lost update | expected-revision head CAS | Keep predecessor current |
| Revoke propagation lag | authoritative deny overlay | Serving blocked; propagation pending |
| Cleanup deletes evidence | pins/reachability/dry-run | Stop cleanup; verified restore only |
| Migration failure | additive current/fresh tests | Stop capability and roll forward |
