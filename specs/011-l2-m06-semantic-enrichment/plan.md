# Implementation Plan: L2-M06 — Semantic Enrichment & Relation Extraction

**Feature**: `011-l2-m06-semantic-enrichment` | **Git branch**: `main` | **Date**: 2026-11-05 | **Spec**: [spec.md](spec.md)

## Summary

Implement L2-M06 as the sole owner of evidence-bound semantic artifacts, deterministic semantic
selection/extraction, bounded model invocation, conflicts, confidence/disposition, immutable review
successors, sealed semantic batches and durable recovery. Delivery starts with additive public
contract bridges and a provider-independent `RULE_ONLY` path, then adds a pinned model adapter and
evaluation. M06 never mutates M04/M05 facts, M08 review state or final publication state.

## Constitution check — pre-design

- [x] One owning module and no feature-first package — all new business behavior lives under
  `semantic_enrichment`; upstream/downstream changes are owner-scoped contract bridges.
- [x] Versioned contract precedes implementation — JSON Schemas in `contracts/` define M06 wire
  shapes; M01/M04/M05/M08 deltas are additive versions and leave V1 unchanged.
- [x] Domain remains framework-free — domain depends on Python standard-library value objects and
  protocols only; Pydantic, SQLAlchemy, Celery and provider clients stay outside domain.
- [x] Cross-module access uses public contracts only — no ORM, repository, application or internal
  imports across M01/M03/M04/M05/M08 boundaries.
- [x] Data/migration ownership is explicit — M06 owns only `m06_*` tables in
  `layer2_processing`; migration follows `l2w4_0001` and is roll-forward.
- [x] Secrets, tenant scope, retries and audit are designed — secret references resolve in the
  adapter, every read is organization/root bound, retries are bounded and invocation audit excludes
  raw prompt/body/chain-of-thought.
- [x] Verification and evidence gates are defined — `T06-01..T06-14`, contract, architecture,
  security, recovery, migration and frozen-corpus gates are mapped in this plan and traceability.

**Gate result**: PASS for planning. No exception or ADR is required. Implementation completion is
still blocked until required owner contracts and configuration gates are satisfied.

## Technical context

**Runtime/dependencies**: Python `3.12.11`; Pydantic `2.13.5`; SQLAlchemy `2.0.52`; Alembic
`1.19.2`; Celery/Redis `5.6.3`/`6.4.0`; PostgreSQL via psycopg `3.3.5`; cryptography `50.0.2`;
`httpx 0.28.1` is promoted from dev to runtime only when the real HTTP model adapter is introduced.
No LangGraph dependency is required for the initial implementation.

**Storage/migration namespace**: owner `L2-M06`; schema `layer2_processing`; tables prefixed
`m06_`; planned revision `l2m06_0001_semantic_enrichment` with `down_revision="l2w4_0001"`.
Only refs, checksums, states and bounded safe metadata are queryable; protected candidate/model
payloads are encrypted object references.

**External systems**: M01 role-based command/status V2; M04 exact normalization/evidence V2; M05
exact identity view V2; M08 review intake/outcome contracts; PostgreSQL; Redis/Celery transport;
encrypted object storage; optional pinned model endpoint through `ModelRunnerPort`. MongoDB and
Google Drive are upstream sources only and are never read directly by M06.

**Performance budgets**: at most 100 candidates and 100 relations per work unit, 32 evidence refs
per candidate, condition depth 5 / nodes 50, page size 500, evidence resolver batch 100, model
4096 input / 1024 output tokens per call, at most 3 calls per agent/generation and 6 per shared
journey, 18,000/6,000 journey tokens, 100,000 run-token cap, 60-second call timeout, at most 3 total
attempts with one request key, committed RPO 0 and resume within 5 minutes. Report p50/p95 latency,
throughput, peak RSS, model usage/cost and review/provider rates rather than applying ingestion SLOs
to model work.

**Compatibility strategy**: additive V2/V1 contracts for missing boundaries; existing V1 wire
shapes and semantics remain unchanged. M06 semantic contracts start at V1. Every immutable update
creates a successor; breaking wire changes require a new major version. A V1-to-V2 M01 adapter is
allowed only for generation 0 when exact role bindings are complete.

## Concrete structure

```text
src/data_platform/layer2/
├── processing_workflow/public/v2/              # M01-owned command/status/input bridge
├── cleaning_normalization/public/v2/           # M04-owned exact batch/evidence bridge
├── entity_resolution/public/v2/                # M05-owned exact identity/review bridge
├── quality_review/public/v1/                    # M08-owned intake/outcome boundary
└── semantic_enrichment/                         # M06 owner
    ├── domain/
    │   ├── canonicalization.py
    │   ├── subjects.py
    │   ├── artifacts.py
    │   ├── conditions.py
    │   ├── temporal.py
    │   ├── conflicts.py
    │   ├── confidence.py
    │   ├── invocations.py
    │   ├── sessions.py
    │   └── errors.py
    ├── application/
    │   ├── commands/                            # consume, extract, validate, seal, recover, review
    │   ├── queries/                             # exact batch/artifact/policy/invocation reads
    │   ├── authorization.py
    │   ├── models.py
    │   └── status.py
    ├── ports/                                   # upstream, evidence, policy, model, persistence,
    │                                             # content, review, messaging, audit, clock/id
    ├── infrastructure/
    │   ├── db/                                  # M06 models/repositories/unit of work
    │   ├── content/                             # encrypted protected payload store
    │   ├── messaging/                           # strict serialization/outbox dispatch
    │   ├── model/                               # bounded runner + optional HTTP adapter
    │   ├── upstream.py
    │   ├── policy_registry.py
    │   └── recovery.py
    ├── public/v1/                               # contracts, schemas, reader, registry, runtime
    ├── workers/                                 # application-only task entry points
    └── composition.py

migrations/layer2/versions/l2m06_0001_semantic_enrichment.py

tests/layer2/
├── unit/semantic_enrichment/
├── contract/semantic_enrichment/
├── integration/semantic_enrichment/
├── security/semantic_enrichment/
├── performance/semantic_enrichment/
├── fixtures/semantic_enrichment/
└── e2e/checkpoints/test_cp_l2_04_m06_boundary.py

integration/layer2/
├── fixtures/semantic-enrichment-v1/
└── evidence/l2-m06-semantic-enrichment-<date>.md

specs/011-l2-m06-semantic-enrichment/
├── plan.md
├── research.md
├── data-model.md
├── contracts/
├── quickstart.md
└── traceability.md
```

## Design artifacts

- [research.md](research.md): resolved architecture, persistence, model, evidence and compatibility
  decisions, including rejected alternatives.
- [data-model.md](data-model.md): aggregate ownership, fields, constraints, indexes and transitions.
- [contracts/](contracts/): JSON Schema 2020-12 boundary drafts and ownership/compatibility matrix.
- [quickstart.md](quickstart.md): reproducible red-to-green validation and evidence commands.
- [traceability.md](traceability.md): BR/AC/NFR/T06 mapping; implementation evidence remains absent.

## Delivery sequence

1. **Contract closure**: validate contract schemas/examples; add M01 V2 role/generation/fence,
   M04 V2 exact batch/evidence, M05 V2 exact identity/member/review receipt and M08 review
   intake/outcome contracts under their owners. Gate: V1 fixtures remain byte/semantic compatible.
2. **M06 domain**: implement canonicalization, typed subjects/artifacts, three-valued conditions,
   temporal policy selection, conflict rules, `SEMCONF-1`, dispositions and invocation budgets.
   Gate: deterministic unit tests cover T06-01..09 and hard-failure precedence.
3. **Application and ports**: implement input resolution, work-unit extraction/validation, conflict
   resolution, assessment, sealing, recovery and review-successor application. Gate: fakes prove
   T06-10..14 without infrastructure imports.
4. **Persistence and recovery**: add roll-forward migration, repositories/UoW, encrypted payload
   references, inbox/effect/outbox, checkpoints and fence/CAS behavior. External calls stay outside
   database transactions. Gate: fresh upgrade, crash windows, duplicate delivery and RPO 0 pass.
5. **Rule-only surface**: compose public readers/registry/runtime, Celery entry points and M01 status
   propagation. Gate: MongoDB-record and Drive PDF/DOCX/TXT fixtures seal exact semantic batches.
6. **Review and downstream boundary**: send idempotent M08 intake, apply exact outcome as immutable
   successor, expose accepted/human-reviewed-only view for M07. Gate: stale outcome and non-accepted
   semantic text fail closed. This does not implement M08 final publication.
7. **Bounded model mode**: add pinned profile resolution, minimal masked context, conservative
   accounting, uncertain-effect reconciliation and one real HTTP adapter. Gate: injection/network/
   budget tests plus frozen three-mode evaluation; absent credentials remain `BLOCKED_CONFIGURATION`.
8. **Evidence**: run lint, type, architecture, unit, contract, integration, security, recovery,
   performance and checkpoint suites; record commit, environment, roots, commands and residual
   external acceptance. M06 can claim intermediate acceptance only; M08 owns final publish.

## Constitution check — post-design

- [x] Domain/application dependency direction is explicit in the proposed tree and ports.
- [x] Each cross-module delta has a named owner and additive compatibility rule.
- [x] M06 persistence has an isolated prefix, migration head and no cross-module join/write.
- [x] Organization isolation, exact binding, integrity, replay and secret safety are blocking gates.
- [x] Local/fake/model evaluation evidence is labeled separately from production acceptance.
- [x] Deferred provider matrix, load/chaos, final publication and M07/M08 implementation retain
  explicit owners and cannot be used for a completion claim.

**Post-design gate result**: PASS. There are no unresolved `NEEDS CLARIFICATION` markers.

## Risks and rollback

| Risk | Control | Rollback / containment |
| --- | --- | --- |
| Upstream V2 contracts are unavailable or inconsistent | Contract tests and exact producer/consumer fixtures land before M06 runtime wiring | Keep M06 disabled; V1 consumers continue unchanged |
| Evidence locator is missing, stale or unauthorized | Resolve exact root/version/checksum with tenant authorization before candidate acceptance | Reject/quarantine candidate; never reconstruct or guess a locator |
| Duplicate, late or uncertain provider effects | Stable request/effect keys, conservative budget reservation, reconciliation and fence/CAS | Reuse committed result or remain `UNCERTAIN_PROVIDER_EFFECT`; no blind retry |
| Model output is injected, unsupported or leaks restricted data | Minimal masked context, allowlisted read-only tools, strict schema/taxonomy/evidence gates | Disable model mode/profile; preserve independent rule-only path |
| Migration or deployment fails after schema creation | Additive nullable-first schema, check-first creation, forward verification on fresh database | Stop rollout and roll forward with corrective revision; never destructive downgrade |
| Review outcome races with rework/cancel | Exact generation/input/fence/target binding and immutable successor | Reject stale outcome without mutation; retain audit and original artifact |
| M06 result is mistaken for final publication | Distinct statuses/contracts and no M08 publication write capability | Expose only intermediate sealed status until M08 final receipt exists |
