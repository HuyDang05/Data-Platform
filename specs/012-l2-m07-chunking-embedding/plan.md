# Implementation Plan: L2-M07 — Chunking & Embedding

**Feature**: `012-l2-m07-chunking-embedding` | **Git branch**: `main` | **Date**: 2026-11-06 | **Spec**: [spec.md](spec.md)

## Summary

Triển khai L2-M07 như owner duy nhất của chunk sets, citation maps, chunk links, embedding jobs/
descriptors/cache metadata và vector artifact references. Delivery bắt đầu từ strict public V1
contracts và deterministic structure-aware chunking; sau đó thêm `TEST_FAKE` chỉ cho fixture,
pinned local `REAL_MODEL` adapter, durable batching/cache/recovery và M08 handoff. Module chỉ stage
encrypted vector payload qua artifact port, không tạo vector index/search và không final publish.

## Constitution check — pre-design

- [x] Một owning module: business behavior nằm trong `chunking_embedding`; M01/M04/M06/M08 changes
  chỉ là producer-owned public bridges.
- [x] Contract-first: JSON Schema drafts định nghĩa chunks, citations, profiles, embedding results,
  readers/events và runtime bridges trước implementation.
- [x] Framework-free domain: domain chỉ dùng Python standard-library value objects; Pydantic,
  SQLAlchemy, Celery, HTTP/model clients và binary storage nằm ngoài domain.
- [x] Public boundaries only: M07 đọc M04 V2 và optional M06 V1 accepted-only readers; không import
  repository/parser/model/private packages hoặc đọc source systems trực tiếp.
- [x] Owned state explicit: M07 chỉ ghi `m07_*` trong `layer2_processing`; vector body ở encrypted
  artifact storage, không sở hữu Layer 3 schema/index.
- [x] Security/recovery blocking: tenant/access/masking/current revoke, exact refs, fencing,
  bounded retry, idempotency, checksum/quarantine và audit là implementation gates.
- [x] Evidence before claims: `T07-01..T07-15`, contract/architecture/security/recovery/resource/
  real-model gates tách rõ; fake/intermediate không được coi final/production.

**Gate result**: PASS cho planning. Không cần ADR/constitution exception và không còn quyết định
scope/semantics/security chưa giải quyết.

## Technical context

**Runtime/dependencies**: Python `3.12.11`; Pydantic `2.13.5`; SQLAlchemy `2.0.52`; Alembic
`1.19.2`; Celery/Redis `5.6.3`/`6.4.0`; PostgreSQL qua psycopg `3.3.5`; cryptography `50.0.2`;
`httpx 0.28.1`. Core không thêm `torch`/`transformers`/model package. Tokenizer và local real-model
runtime nằm sau ports; operator phải pin artifact/runtime/digest trước khi chọn adapter cụ thể.

**Storage/migration namespace**: owner `L2-M07`; schema hiện hữu `layer2_processing`; tables prefix
`m07_`; planned revision `l2m07_0001` với `down_revision="l2m06_0001"`. Queryable rows giữ refs,
checksums, states và safe bounded metadata; chunk text/vector bytes dùng encrypted artifact refs.

**External systems**: M01 `ProcessingStepCommandV2`/snapshot/fence; M04 normalization/evidence V2;
optional M06 semantic batch V1 accepted-only; M08 review/final gate; PostgreSQL; Celery/Redis;
encrypted artifact storage; pinned tokenizer và local embedding runtime qua ports. MongoDB/Drive và
Layer 3 vector services không được gọi trực tiếp bởi M07 domain/application.

**Performance/resource budgets**: min/target/hard max `200/500/700`; overlap≤64; page≤500; evidence
resolver batch≤100; tối đa hai reader pages và một embedding batch/work unit; text budget mặc định
2 MiB; batch≤32 và còn bị hạ bởi profile items/tokens/request bytes; timeout 60s; shard≤256 rows hoặc
4 MiB; float32 L2 tolerance `1e-4`; norm>1e-12; committed RPO=0; resume≤5 phút. Báo p50/p95,
throughput, peak RSS, token/bytes, cache/failure thay vì áp ingestion/retrieval target.

**Compatibility strategy**: M07 contracts bắt đầu V1. Missing M01/M04/M08 surfaces là additive;
V1 shapes giữ nguyên. Exact version/checksum/profile bắt buộc và retry không resolve `latest`.
Breaking wire change cần new major. `DOCUMENT_TEXT` default; other modes capability/profile-gated.

## Concrete structure

```text
src/data_platform/layer2/
├── processing_workflow/public/v2/              # M01-owned M07 bridge
├── cleaning_normalization/public/v2/           # M04-owned hierarchy/evidence bridge
├── semantic_enrichment/public/v1/              # M06-owned accepted-only reader
├── quality_review/public/v1/                    # M08-owned review/final bridge
└── chunking_embedding/                          # M07 owner
    ├── domain/                                  # policy, spans, chunks, citation, packing,
    │                                            # embedding, vector, metrics, session, errors
    ├── application/commands/                    # plan/build/validate/embed/reconcile/seal/review
    ├── application/queries/                     # chunks/citations/descriptors/lineage
    ├── ports/                                   # upstream/tokenizer/provider/cache/artifact/etc.
    ├── infrastructure/
    │   ├── db/
    │   ├── tokenizer/
    │   ├── embedding/
    │   ├── vector_payload.py
    │   ├── artifact_writer.py
    │   └── recovery.py
    ├── public/v1/
    ├── workers/
    └── composition.py

migrations/layer2/versions/l2m07_0001_chunking_embedding.py

tests/layer2/{unit,contract,integration,security,performance}/chunking_embedding/
tests/layer2/fixtures/chunking_embedding/
tests/layer2/e2e/checkpoints/test_cp_l2_04_retrieval_preparation.py

integration/layer2/fixtures/chunking-embedding-v1/
integration/layer2/evidence/l2-m07-chunking-embedding-<date>.md

specs/012-l2-m07-chunking-embedding/{plan.md,research.md,data-model.md,contracts/,quickstart.md}
```

## Design artifacts

- [research.md](research.md): tokenizer/model boundary, identity, packing, cache, vector encoding,
  persistence, recovery và compatibility decisions.
- [data-model.md](data-model.md): aggregates, fields, constraints, indexes, relations và transitions.
- [contracts/](contracts/): strict JSON Schema drafts cho chunk/citation, embedding/vector,
  readers/events và runtime bridges.
- [quickstart.md](quickstart.md): red-to-green validation cho `T07-01..T07-15` và evidence.
- [traceability.md](traceability.md): BR/AC/NFR/T07 mapping; chưa có implementation evidence.

## Delivery sequence

1. **Contract closure**: validate schemas/examples; verify M04 hierarchy/evidence, M01 command/input,
   M06 accepted-only và M08 consumer. Gate: predecessor fixtures compatible; unknown/major rejected.
2. **Deterministic domain**: policies, partitions, atomic units, packing, safe split/overlap,
   table/record rendering, identity, citations và metrics. Gate: `T07-01..04`, `T07-09..11`,
   `T07-15` pass without provider.
3. **Application/ports**: exact planning, partition build, citation validation, embedding input,
   reconciliation, sealing, lineage và review outcome. Gate: fakes prove states/failures.
4. **Persistence/recovery**: additive migration, UoW, inbox/effect/outbox, checkpoints, fence/CAS,
   cache quarantine và encrypted refs. External calls outside DB transaction. Gate: crash/RPO=0.
5. **Development embedding**: explicit `TEST_FAKE` for fixtures; reject at real/final gate. Gate:
   cache/partial/wrong-dimension tests run locally without quality claim.
6. **Pinned local real model**: operator-published profile/artifact/tokenizer/runtime; enforce limits,
   fingerprint/dimension/finite/norm and `FLOAT32_LE`. Gate: real smoke records full provenance.
7. **Integration surfaces**: worker/registry, M01 status, readers/events, safe L5 preview, optional
   accepted M06 mode and M08 gate. Incomplete required embeddings never commit/publish.
8. **Evidence**: lint/type/architecture/unit/contract/integration/security/recovery/resource/E2E;
   record commit/environment/roots/profiles/commands. Checkpoint changes only via evidence workflow.

## Constitution check — post-design

- [x] Tree preserves domain→application→ports/infrastructure direction.
- [x] Cross-module deltas have owner/version/compatibility; no private-import shortcut.
- [x] `m07_*` state/migration isolated; no cross-module writes or Layer 3 schema.
- [x] Tenant/access/masking/revoke, exact binding, integrity, idempotency and recovery block release.
- [x] Deterministic, fake, real-model, M08-final and production evidence remain distinct.
- [x] Deferred retrieval/index/provider-matrix/load/chaos cannot support completion claim.

**Post-design gate result**: PASS. Không còn planning clarification chưa giải quyết và không cần waiver.

## Risks and rollback

| Risk | Control | Rollback / containment |
| --- | --- | --- |
| M04 source map insufficient | Exact fixture; truthful element fallback | Disable/full-rechunk with reason; never invent locator |
| Tokenizer/model missing/drifts | Pin digest/runtime/dimension; preflight | Disable profile; no latest/paid fallback |
| Packing loses meaning | Atomic units, bounded repack, coverage invariants | Fail partition; preserve prior set |
| Cache leaks/corrupts | Scoped key + checksum/access validation | Quarantine→miss; no cross-scope fallback |
| Provider misbinds rows | Stable IDs, envelope validation | Reject envelope; retry verified missing only |
| Crash duplicates effects/cost | Durable keys/checkpoints/reconcile/fence | Reuse result; report billing uncertainty |
| Migration fails | Additive check-first revision, upgrade tests | Stop capability; roll forward, never drop history |
| Fake/intermediate mistaken final | Explicit execution/state and M08 authority | Report blocked; disable final workflow |
| Scope expands to index/search | Artifact-port-only writer + architecture test | Reject; defer to Layer 3/4 |
