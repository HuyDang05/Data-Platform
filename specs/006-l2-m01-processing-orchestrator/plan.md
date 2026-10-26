# Implementation Plan: L2-M01 — Processing Workflow Orchestrator

**Branch metadata**: `006-l2-m01-processing-orchestrator`  
**Working branch at planning time**: `main`  
**Date**: 2026-10-26  
**Spec**: [spec.md](spec.md)

## Summary

Implement L2-M01 as the sole owner of Layer 2 workflow intake and durable orchestration state.
PostgreSQL state in `layer2_processing.m01_*` is authoritative; JSON broker deliveries are
at-least-once wake-ups carried through durable inbox/outbox records. Framework-free domain state
machines make every transition deterministic, while optimistic revisions and monotonic fencing
tokens reject concurrent or stale effects.

The module consumes only the canonical Layer 1 publication event through
`data_platform.layer1.contracts.v1`. It publishes DRAFT v1 step commands, consumes DRAFT v1 step
statuses and never calls a provider/content reader. Initial downstream behavior is exercised with
contract consumers and deterministic fixtures; no M02–M08 business algorithm is implemented by
this plan.

## Scope lock

### Included

- Versioned M01 intake receipt, step command/status, workflow control and run-status contracts.
- Canonical L1 event validation, transport and semantic deduplication, quarantine and audit.
- Immutable workflow snapshot selection for MongoDB and Drive assets.
- Run/step state machines, conditional branch activation and M08 dependency gating.
- Durable pause/resume/cancel/replay, retry/deadline/budget, checkpoint and effect-receipt linkage.
- M01-owned SQL models/repositories, forward migration, inbox/outbox dispatcher and scheduler/
  recovery worker shells.
- Read-only application query surface; no new management HTTP/UI route in this module increment.
- Contract, domain, application, architecture, migration, integration, security, recovery and
  bounded performance evidence for the M01-owned portion of CP-L2-01/02.

### Excluded

- Provider reads and business processing in M02–M08.
- Layer 1 internal imports, tables, ORM, repositories or management projection.
- New Docker/Kubernetes/deployment topology or full load/chaos/observability hardening.
- Production Layer 3 catalog/search/vector ownership.
- Global API/worker bootstrap activation before CP-L2-01 approval.
- Any claim that M02, M03, M04 or M08 business behavior is complete.

## Constitution check

| Gate | Result | Plan evidence |
| --- | --- | --- |
| One owning module and no feature-first package | PASS | All behavior lives under `layer2/processing_workflow`; generic Layer 2 composition contains wiring only. |
| Versioned contract precedes implementation | PASS | DRAFT JSON Schemas and examples are planned before domain/application tasks. Existing L1 contracts are referenced, not copied. |
| Domain remains framework-free | PASS | Domain uses Python values/state machines only; Pydantic, SQLAlchemy and Celery remain in public/infrastructure surfaces. |
| Cross-module access uses public contracts only | PASS | L1 imports are restricted to `layer1.contracts.v1`; M02–M08 interact only through M01 public v1 command/status contracts and their future public artifacts. |
| Data/migration ownership is explicit | PASS | M01 alone writes `layer2_processing.m01_*`; other modules receive messages and never query M01 tables. |
| Secrets, tenant scope, retries and audit are designed | PASS | Organization binding, secret/payload exclusion, bounded retry, durable idempotency, fencing and append-only decisions are explicit. |
| Verification and evidence gates are defined | PASS | [quickstart.md](quickstart.md) and [traceability.md](traceability.md) define contract through checkpoint evidence without premature PASS. |

No constitutional exception or ADR is required. Direct Layer 1 reads, shared business tables,
broker-owned state or content-bearing messages would fail this gate.

## Technical context

**Runtime/dependencies**: Python 3.12.11; existing Pydantic 2.13.5, SQLAlchemy 2.0.52, Alembic
1.19.2, psycopg 3.3.5, Celery 5.6.3, Redis client 6.4.0, pytest 9.1.1, jsonschema 4.25.1,
Ruff 0.16.6 and mypy 2.3.1. No new dependency or provider SDK.

**Storage/migration namespace**: L2-M01 owns `layer2_processing.m01_*`. First business revision is
planned as `l2m01_0001_processing_workflow`, using `alembic-layer2.ini` and
`alembic_version_layer2`. Global ordered migration composition is changed only with runtime gate
approval.

**Messaging/external systems**: canonical L1 `EventEnvelopeV1`; PostgreSQL; existing JSON-only
Celery/Redis transport through application ports; M02–M08 contract consumers; shared clock/ID/audit
ports. The broker is never the run, lease or dedupe source of truth.

**Performance budgets**: 99% durable intake outcome/run identity within 5 seconds at the reference
workload of 1,000 published assets per event and no more than seven snapshot nodes per asset;
recovery eligibility within one lease interval; bounded pages of 200 run/step projection rows;
domain/application branch coverage target ≥90% while repository-wide coverage remains ≥85%.

**Compatibility strategy**: M01 contracts begin DRAFT at strict `1.0`. Additive optional fields
require producer/consumer fixture evidence before minor registration; required-field, enum/state or
semantic changes require a new major. Unsupported major is quarantined. No dual representation of
the Layer 1 event is introduced.

**Open technical unknowns**: None. Queue endpoints, credentials, concrete deadlines and policy
limits are environment/policy inputs bounded by these contracts, not unresolved design choices.

## Core design

### Intake and semantic identity

1. Parse the canonical envelope through Layer 1 public v1 types and validate event type/version,
   aggregate identity/version and complete organization/source/config/manifest/reference/asset
   bindings.
2. Persist a delivery inbox row keyed by organization plus `event_id` and a payload digest. A reused
   event ID with another digest is quarantined.
3. Derive the semantic intake key from contract major, organization, source, config version,
   manifest ID and manifest version. One partial unique constraint permits only one ORIGINAL run;
   replays carry distinct run IDs and an explicit lineage link.
4. In one transaction, seal the snapshot, create run/step state, write intake outcome/audit and add
   scheduler wake-up to the outbox. Redelivery returns the prior receipt.

### Snapshot and DAG

- One versioned orchestration policy is resolved before sealing. The snapshot stores its exact
  version/checksum, asset routes, allowed nodes/edges, conditional rules, deadline and budgets.
- MongoDB assets create M02 → M04 nodes; Drive PDF/DOCX/TXT create M03 → M04 nodes.
- M05/M06/M07 nodes and conditions are declared in the sealed snapshot. M04 status can activate or
  skip those nodes based only on immutable artifact references/kinds allowed by the snapshot.
- M08 depends on every activated downstream branch. A later default-policy change cannot mutate an
  active, resumed or replayed snapshot.

### Durable dispatch and recovery

- State transition and outbox command intent commit atomically. Dispatch retries reuse command ID
  and semantic effect key.
- Step claims increment attempt and fencing token and set a bounded lease. Heartbeat/status must
  carry the accepted token; stale-token changes are audited no-ops.
- Lease expiry transitions eligible work to retry wait, preserves the checkpoint/effect key and
  issues a higher token within snapshot budget.
- Consumer status commits checkpoint, artifact/evidence references and effect receipt atomically
  with the step transition. Payload bytes or business records are rejected at contract ingress.

### Control and replay

- A control-command inbox deduplicates by organization plus command ID and rejects same-ID/different-
  digest conflicts.
- Pause stops activation/dispatch and waits for safe checkpoints; resume keeps snapshot and
  completed steps; cancel permanently blocks new work and fences in-flight attempts.
- Replay accepts only terminal runs, creates new run/step identities, copies the sealed snapshot and
  reuses semantic effect keys. An existing effect receipt completes the corresponding replay step
  without repeating the business effect.

## Concrete structure

```text
src/data_platform/layer2/processing_workflow/
├── domain/
│   ├── identifiers.py
│   ├── intake.py
│   ├── policy.py
│   ├── snapshots.py
│   ├── runs.py
│   ├── steps.py
│   ├── decisions.py
│   └── errors.py
├── application/
│   ├── commands/
│   │   ├── consume_manifest.py
│   │   ├── apply_step_status.py
│   │   ├── control_run.py
│   │   ├── recover_leases.py
│   │   └── dispatch_ready_steps.py
│   ├── queries/
│   ├── models.py
│   └── authorization.py
├── ports/
│   ├── persistence.py
│   ├── messaging.py
│   ├── policy.py
│   ├── clock.py
│   └── audit.py
├── infrastructure/
│   ├── db/
│   ├── messaging/
│   ├── policy_catalog.py
│   └── recovery.py
├── public/v1/
├── workers/
└── composition.py

migrations/layer2/versions/
└── l2m01_0001_processing_workflow.py

tests/layer2/
├── unit/processing_workflow/
├── contract/processing_workflow/
├── integration/processing_workflow/
├── security/processing_workflow/
├── performance/processing_workflow/
├── architecture/
└── e2e/checkpoints/

specs/006-l2-m01-processing-orchestrator/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
├── quickstart.md
└── traceability.md
```

No provider adapter, content reader, parser, normalizer, model client, embedding client or quality
engine is added under M01.

## Design artifacts

- [research.md](research.md): resolved durability, idempotency, snapshot, contract and activation decisions.
- [data-model.md](data-model.md): owned aggregates, records, constraints and state transitions.
- [contracts/README.md](contracts/README.md): DRAFT schemas/examples and compatibility policy.
- [quickstart.md](quickstart.md): planned reproducible validation and checkpoint scenarios.
- [traceability.md](traceability.md): requirement-to-design/contract/test/evidence map.

## Delivery sequence

1. Review/register M01 DRAFT schemas and shared producer/consumer fixtures; do not change maturity.
2. Implement framework-free identity, intake validation, snapshot/DAG and run/step/control state
   machines with exhaustive transition tests.
3. Implement application use cases and ports for inbox, persistence, policy, outbox, status,
   control, clock, audit and projections.
4. Add M01 SQL persistence and `l2m01_0001`; prove fresh upgrade, repeatability, independent head,
   ownership constraints and forward corrective rollback strategy.
5. Add JSON messaging adapters, outbox dispatcher, scheduler/recovery workers and deterministic
   M02/M03/M04/M08 contract consumers. They return references/status only and implement no business
   algorithm.
6. Add capability-gated Layer 2 composition. Keep global bootstrap unmounted until CP-L2-01 is
   explicitly approved from evidence.
7. Run contract, unit/property, architecture, migration, integration, security, recovery and bounded
   performance suites; update registries/traceability/evidence with actual results.
8. CP-L2-02 remains pending until the separately specified M04 public artifact contract and real
   consumer compatibility exist.

## Verification strategy

- Contract tests validate schemas/examples, L1 fixture consumption, additive compatibility,
  unsupported-major quarantine, prohibited payload fields and correlation/causation continuity.
- Domain/property tests cover all legal/illegal run and step transitions, 100 delivery/control
  repetitions, DAG determinism, snapshot checksum stability and conditional branch permutations.
- PostgreSQL tests cover unique keys, revision compare-and-set, lease/fence races, inbox/outbox
  atomicity, lost acknowledgement, effect receipt reuse, replay lineage and migration paths.
- Security tests cover organization mismatch at every ingress/query, secret/content canaries,
  reference inactive paths and safe errors/audit.
- Recovery tests crash at every transaction/publish/status boundary and prove checkpoint resume with
  zero duplicate effect.
- Bounded performance tests measure 1,000 assets, projection pagination and lease recovery; full
  load/chaos testing remains explicitly deferred.
- Architecture tests prove M01 domain framework freedom, no cross-module internals and zero Layer 1
  table/provider-reader access.

## Risks and rollback

- **Duplicate effects across crash boundaries**: stable effect keys plus consumer effect receipts;
  never claim exactly-once transport. Quarantine ambiguous receipts.
- **Snapshot drift**: canonical snapshot checksum and immutable rows; reject mutation and replay by
  reference to the sealed snapshot.
- **State race/stale worker**: expected revisions and monotonic fencing tokens; stale completion is
  an audited no-op.
- **Step explosion**: policy-bounded assets/nodes, deterministic preflight and no partial run on
  budget failure.
- **Downstream contract absence**: use DRAFT contract fixtures only; keep runtime gate closed and
  CP-L2-02 pending until owner specs accept contracts.
- **Secret/content leak**: strict allowlist schemas plus canaries across database, broker, logs,
  audit and projections; any hit blocks release and requires evidence cleanup.
- **Rollback**: disable M01 composition/worker bindings, stop dispatch, let leases expire, preserve
  inbox/snapshots/runs/audit/effect receipts and use a forward corrective migration. Never delete
  semantic intake keys or reinterpret committed snapshots.

## Post-design constitution re-check

PASS. The design keeps one M01 owner, contract-first public boundaries, framework-free domain,
owner-only `m01_*` writes, secret-free messages, tenant isolation, bounded durable recovery and
evidence-before-claims. It creates no provider/content behavior, imports no Layer 1 internals and
does not activate global runtime or mark CP-L2-01/02 PASS.
