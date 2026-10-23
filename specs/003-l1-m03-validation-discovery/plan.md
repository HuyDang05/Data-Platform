# Implementation Plan: L1-M03 — Connection Validation & Source Discovery

**Branch**: `003-l1-m03-validation-discovery` | **Date**: 2026-10-12 | **Spec**: [spec.md](spec.md)

## Summary

Deliver L1-M03 as the durable Layer 1 orchestration module for connection validation, technical-metadata discovery, deterministic manifest generation, change classification, observed health, immutable read-reference lifecycle, and an atomic publication cutover with M01. PostgreSQL is the L1-CP03 real integration path; all six source types share the same provider-neutral M02 contracts and M03 canonicalization/classification rules.

The implementation uses PostgreSQL-owned durable state and leases, Celery/Redis only as an at-least-once wake-up mechanism, strict versioned contracts, and a single database transaction for publication. M03 owns the publish use case; M01 and M03 participant implementations write only their own tables inside a composition-supplied transaction and communicate through public application contracts.

## Scope lock for this plan

### Included

- Converge the M03-owned L1-C05 consumer contract before implementation and add strict DRAFT contracts for run results, health, manifests, read references, publication facts, events, errors, and management behavior.
- Framework-free state machines, validation sequencing, retry/budget policy, discovery checkpoint/replay, canonicalization, fingerprinting, six-source classification, publication gates, reference lifecycle, retention, and sanitization rules.
- M03-owned PostgreSQL tables and forward migration in the existing `layer1_integration` schema, using the `m03_` table prefix and a new migration after `l1m01_0001`.
- Durable command receipts, worker claims/leases, inbox deduplication, audit, and transactional outbox.
- M01-owned participant changes for a versioned publication fact and atomic config transition without exposing an M01 repository to M03.
- Management API, worker entry points, Layer 2 resolve/renew boundary, and M01 revoke-intent consumer.
- Real PostgreSQL CP03 journey plus deterministic M02 gateways for fault, ordering, six-source, and prohibited-payload cases.
- Contract, unit, architecture, migration, integration, security, performance, recovery, and evidence gates required by the spec.

### Dependency gates

- L1-C05 must be accepted by both M03 consumer and M02 producer before its runtime model is implemented.
- M02 exact-pin resolution and normalized validation/discovery contracts are usable as a business-logic baseline, but CP03 cannot pass until PostgreSQL conformance and operational security behavior are evidenced.
- M01 publication participation, `ReferenceRevokeOutcomeV2`, and the Layer 1 error-catalog successor require consumer compatibility review before contract maturity changes.
- Global `LAYER1_IMPLEMENTED` remains `False` until CP03 evidence is approved; this plan does not itself authorize activation.

### Excluded

- Provider SDK ownership or provider-native transport logic; those remain in M02 adapters.
- Layer 2 ingestion, business data reads, profiling, semantic classification, parsing, normalization, or quality work.
- Layer 5 UI implementation; M03 supplies only sanitized API/projection contracts.
- Promotion to published contract maturity, production deployment, or a CP03 PASS without the recorded gates.

## Constitution check

| Gate | Result | Plan evidence |
| --- | --- | --- |
| One owning module and no feature-first package | PASS | Production behavior lives under `layer1/validation_discovery`; coordinated M01 changes remain in M01, while `layer1/composition.py` contains wiring only. |
| Versioned contract precedes implementation | PASS | `contracts/` defines DRAFT JSON Schema/OpenAPI candidates, including a converged C05 and major-version successors where existing v1 meaning cannot be changed compatibly. |
| Domain remains framework-free | PASS | State machines, canonicalization, classification, budgets, and lifecycle policies depend on Python values only; Pydantic, SQLAlchemy, Celery, and FastAPI stay outside domain. |
| Cross-module access uses public contracts only | PASS | M03 consumes M01 snapshots and M02 ports; M01 publication and revoke outcomes use versioned participant/event contracts. No repository, ORM model, or internal service crosses a module boundary. |
| Data/migration ownership is explicit | PASS | M03 alone writes `m03_*`; M01 alone writes `m01_*`. A shared transaction coordinates participant calls but grants no cross-table write authority. |
| Secrets, tenant scope, retries and audit are designed | PASS | Secret-reference-only state, tenant/audience checks, pre/post-DNS egress policy, bounded retry/deadline, durable idempotency, append-only audit, and sink sanitization are explicit. |
| Verification and evidence gates are defined | PASS | Contract through performance/recovery suites and the CP03 evidence bundle are listed in this plan and [traceability.md](traceability.md). |

No constitutional exception or ADR is required. A saga or independent M01/M03 commits would violate the atomic-outcome requirement and are not permitted by this plan.

## Technical context

**Runtime/dependencies**: Python 3.12.11; existing SQLAlchemy 2.0.52, Alembic 1.19.2, FastAPI 0.141.1, Pydantic 2.13.5, Celery 5.6.3, Redis 6.4.0, Psycopg 3.3.5, pytest 9.1.1, jsonschema 4.25.1, Ruff 0.16.6, and mypy 2.3.1. No provider SDK is added by M03.

**Storage/migration namespace**: M03 owns `layer1_integration.m03_*`; first revision `l1m03_0001` follows `l1m01_0001`. Downgrade removes only M03 objects and never drops the shared schema or M01 tables.

**External systems**: M01 public source/config/publication participant; M02 exact descriptor and technical validation/discovery ports; secret resolver/egress/TLS policy ports; PostgreSQL; Redis/Celery; immutable artefact store for manifests over 10 MiB; Layer 2 workload-identity consumer.

**Performance budgets**: healthy validation p95 ≤20 s; discovery ≤60 s at the spec reference volumes; API payload ≤1 MiB; inline manifest ≤10 MiB; page ≤1,000; evidence ≤32 KiB; unit/application branch coverage target ≥90%.

**Compatibility strategy**: new M03 contracts start at strict `1.0`; the still-DRAFT C05 may converge in place before baseline; the already consumed narrow revoke outcome and M01-shaped Problem Details receive v2 successors; events are additive within v1 only when meaning/requiredness is unchanged.

**Open technical unknowns**: None. Environment endpoints and credentials are deployment inputs, not design clarifications.

## Contract ownership and convergence

| Boundary | Owner | Decision |
| --- | --- | --- |
| Validation/step/discovery results and observed health | M03 | Strict v1 M03 projections; M02 native facts are inputs, not public run results. |
| L1-C05 `TechnicalDiscoveryPageV1` | M03 consumer, M02 producer | Replace the candidate shape before baseline with page identity/fingerprint, bounded size, coverage delta, ordering, and bound opaque cursor. |
| `SourceManifestV1` | M03 | Immutable content with inline or immutable artefact representation and named canonicalization algorithm. |
| `ConnectorReadReferenceV1` | M03 lifecycle; M02 capability semantics | Full lifecycle/public shape; never contains material or a secret URI. |
| `M03PublicationFactV1` | M03 | Replaces the insufficient internal `PublishFact` after M01 consumer review. |
| M01 publication participant | M01 | Validates and applies only the config transition/audit/outbox portion inside the supplied transaction. |
| `ReferenceRevokeOutcomeV2` | M03 | New major because organization/config/count/version fields are required; v1 remains readable during migration. |
| `ProblemDetailsV2` | Layer 1 API contract owner | New major with a Layer 1 error-code string/catalog version rather than the M01-only enum. |
| Six M03 event types | M03 | One strict envelope family with event-specific sanitized payloads, aggregate ordering, and consumer dedupe keys. |

## Core flows

### Validation and discovery

1. API authorizes organization/role, resolves the immutable M01 config snapshot and exact M02 descriptor, canonicalizes the request, and persists one idempotent `QUEUED` run plus outbox wake-up.
2. A worker atomically claims the durable row with a lease; Celery delivery alone never establishes ownership.
3. Validation executes seven ordered steps through ports, sanitizes before persistence, short-circuits after failure, and projects a versioned health observation.
4. Discovery checks exact successful validation age and snapshots, accepts bound C05 pages, records one page fingerprint/checkpoint per page identity, and resumes only under the original config/adapter/policy/budget snapshot.
5. Successful discovery canonicalizes allowlisted structures, computes `sha256-canonical-json-v1`, classifies against the current manifest/read facts, and stores an immutable candidate. Partial/failed/expired runs cannot create a publishable candidate.

### Atomic publication

1. M03 revalidates authorization, candidate/config/adapter/validation/discovery age and snapshots, current manifest, and breaking acknowledgement.
2. The M03 publish coordinator enters a composition-supplied PostgreSQL transaction and invokes the public M01 publication participant plus the M03 participant.
3. M01 locks and transitions its config and writes its audit/outbox; M03 allocates the manifest version, supersedes the current manifest, revokes the old reference, issues the replacement, and writes M03 audit/outbox/receipt. Each participant writes only its tables.
4. One outer commit makes all effects visible. Any participant failure rolls back every effect. Same-key replay returns the committed receipt; a lost response creates nothing new.
5. `NO_CHANGE` records the discovery outcome/event but skips the publication transaction and creates no manifest/reference.

### Reference and revoke lifecycle

- Resolve/renew re-check tenant, audience, source/config/manifest/adapter state and expiry; the result carries `credential_ref_id`, never credential material.
- Renew creates a new reference and revokes the old one in one M03 transaction.
- M01 revoke intent is durably accepted through an inbox receipt, applied idempotently, and answered with `ReferenceRevokeOutcomeV2`; duplicate delivery has one effect.

## Concrete structure

```text
src/data_platform/layer1/validation_discovery/
├── domain/
│   ├── runs.py
│   ├── validation.py
│   ├── discovery.py
│   ├── canonicalization.py
│   ├── classification.py
│   ├── manifests.py
│   ├── references.py
│   ├── publication.py
│   ├── retention.py
│   └── errors.py
├── application/
│   ├── commands/
│   ├── queries/
│   ├── ports/
│   ├── models.py
│   └── authorization.py
├── contracts/v1/
├── api/
├── infrastructure/
│   ├── db/
│   ├── artefacts/
│   ├── outbox_dispatcher.py
│   └── sanitization.py
├── workers/
└── composition.py

src/data_platform/layer1/source_registry/
├── application/ports/publication.py       # M01-owned participant contract
└── application/commands/participate_publish.py

migrations/layer1/versions/
└── l1m03_0001_validation_discovery.py

tests/layer1/
├── unit/validation_discovery/
├── contract/validation_discovery/
├── integration/validation_discovery/
├── security/validation_discovery/
├── performance/validation_discovery/
├── architecture/test_validation_discovery_boundaries.py
└── e2e/checkpoints/test_cp03_postgresql_layer1.py

specs/003-l1-m03-validation-discovery/
├── plan.md
├── research.md
├── data-model.md
├── contracts/
├── quickstart.md
└── traceability.md
```

`layer1/composition.py` may create the shared transaction scope and wire public participants only after checkpoint approval. It contains no business policy and performs no table writes itself.

## Design artifacts

- [research.md](research.md): resolved architectural and compatibility decisions.
- [data-model.md](data-model.md): aggregates, durable records, constraints, and transitions.
- [contracts/README.md](contracts/README.md): DRAFT machine-readable contract index and compatibility notes.
- [quickstart.md](quickstart.md): reproducible validation and CP03 evidence guide.
- [traceability.md](traceability.md): BR/AC → design → contract → planned test → evidence.

## Delivery sequence

1. Review C05, publication, revoke-outcome v2, error v2, manifest/reference, event, and management contract candidates; register ownership without changing maturity prematurely.
2. Implement framework-free IDs/enums/value objects, run state machines, validation policy, canonicalization/fingerprint, diff/classification, manifest/reference lifecycle, and retention rules.
3. Implement M03 commands/queries and ports for M01 snapshots/participant, M02 operations, clocks/IDs, secret/egress policy, artefact store, persistence, queue, audit, and outbox.
4. Add M03 SQLAlchemy adapters and `l1m03_0001`; prove fresh upgrade, upgrade after M01, repeatability, ownership, and M03-only downgrade behavior.
5. Add the M01-owned publication participant and composition transaction adapter; fault-test every mandatory effect and same-key replay.
6. Add FastAPI management/Layer 2 surfaces, Celery worker shells, durable lease/recovery, revoke consumer, and outbox dispatcher.
7. Add unit, contract, architecture, integration, security, performance, retention/restore, and PostgreSQL CP03 tests with ≥90% M03 domain/application coverage.
8. Record evidence and update integration registries/checkpoints only to the maturity actually demonstrated. Activate global composition only after explicit CP03 approval.

## Verification strategy

- Contract tests validate all schemas, examples, OpenAPI references, unknown-field/enum rejection, v1/v2 compatibility decisions, C05 producer fixtures, and forbidden payload fields.
- Property/unit tests cover 100 ordering permutations, Unicode/number/time canonicalization, duplicate identity, classification precedence, state transitions, retry/budget boundaries, and reference renewal/revoke races.
- PostgreSQL integration tests cover partial unique indexes, lease claims, page replay/corruption, migration paths, inbox/outbox dedupe, atomic publish rollback, lost responses, expiry, cleanup, and restore integrity.
- Security tests exercise tenant/role/audience isolation, secret canaries across every sink, evidence truncation, native exception sanitization, TLS-before-credential and pre/post-DNS egress failure, and prohibited business operations.
- Performance/resource tests measure the spec reference volumes, page/memory bounds, 32 KiB evidence, 1 MiB API, inline/external 10 MiB manifest boundary, queue/outbox behavior, and telemetry cardinality.
- CP03 runs a real PostgreSQL source/config → validate → discover → canonicalize → publish → resolve journey through public contracts with a Layer 2 stub and no business-row query.

## Risks and rollback

- **Atomic coordination regression**: forbid independent M01/M03 commits; retain participant fault injection and one-transaction assertions. Roll back application wiring, not committed publication history.
- **C05 producer drift**: require M02 fixtures and contract tests before M03 runtime mapping; reject unknown or mismatched page identity/cursor.
- **Secret/native payload leak**: sanitize at ingress before persistence and again at public sinks; a canary hit blocks release and triggers evidence cleanup under audit.
- **Large manifest or memory pressure**: stream pages into canonical candidate storage and externalize over 10 MiB; never require all provider pages in memory.
- **Worker duplication/stall**: PostgreSQL lease and compare-and-set transitions are authoritative; redelivery is expected and bounded recovery preserves exactly-once effects.
- **Contract migration breakage**: retain readable v1 revoke/error forms during consumer migration; promote v2 only after fixtures pass.
- **Rollback**: disable M03 routes/workers/composition bindings, stop new work, drain/expire leased runs, preserve immutable manifests/audit, and use a forward corrective migration. Never drop shared schema, M01 state, published evidence, or active reference history as an operational rollback.

## Post-design constitution re-check

The design preserves a single M03 owner, contract-first boundaries, framework-free domain logic, module-owned writes, forward migration ownership, bounded recoverable work, and evidence-before-claims. The shared PostgreSQL transaction coordinates public module participants without granting cross-module repository access. No unresolved clarification, constitutional exception, or checkpoint claim remains.

## 2026-10-22 provider-neutral execution delta

Every new run freezes connector identity together with its exact adapter pin, configuration ID/hash,
policy and budget. Retry/resume reuse that snapshot and resolve the same registry entry; there is no
latest-version selection. Technical projection now models provider-native identity and hierarchy for
MongoDB and Drive. File eligibility is conservative and does not reuse MongoDB rules. These changes
do not alter the NOT PASS status of CP03-v2.

## 2026-10-23 durable Google Drive traversal delta

Google Drive discovery persists a credential-free BFS checkpoint in the existing M03 checkpoint
row after every provider page. The immutable state includes current folder/page token, pending
queue, visited folders, stable-ID dedup set and page/item/byte counters. Restart resumes that state;
cancellation, deadline and execution budgets are checked before another provider call, and only a
complete traversal may create a candidate. Automated CP-L1-C evidence passes; live provider
acceptance remains `PENDING_EXTERNAL` and does not promote CP03-v2.
