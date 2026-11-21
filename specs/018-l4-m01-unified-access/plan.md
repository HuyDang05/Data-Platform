# Implementation Plan: L4-M01 - Unified Data & Knowledge Access API

**Branch**: `main` | **Date**: 2026-11-21 | **Spec**: [spec.md](spec.md)
**Feature directory**: `specs/018-l4-m01-unified-access` | **Initial gates**: L4-CP00 and L4-CP01

## Summary

Create one module-first `layer4.unified_access` package that owns strict public query/response/error/
capability contracts, validates the ingress boundary, obtains a server-owned principal, and runs one
observable fail-closed orchestration use case. The use case performs M08 PRE before any L3 call, pins
L3-M04 heads per scope, calls only versioned M02-M08 ports, enforces one total deadline, performs
POST and eligibility revalidation, acknowledges safe audit metadata, and only then releases a public
response.

The first delivery lane is CP01: contracts, pure domain rules and orchestration against reviewed
fakes, with no business content. CP02 adds the exact structured plus lineage vertical slice only
after real L3-M01/L3-M04 producer-consumer evidence. Vector, graph and additional transports remain
capability-disabled until their owning contracts and checkpoints pass. M01 owns no policy, plan,
retrieval algorithm, evidence composition, business storage or Layer 3 current truth.

## Constitution check

- [x] **One owning module**: all changed M01 behavior lives under `layer4.unified_access`; endpoints,
  transports and checkpoints do not become new modules.
- [x] **Contract first**: strict DRAFT V1 JSON schemas, examples and OpenAPI precede runtime code.
- [x] **Framework-free domain**: request state, snapshot/status/error rules, limits and cursor claims
  use standard-library values; Pydantic and transport libraries remain outside domain.
- [x] **Public boundaries only**: M01 depends on M02-M08 and L3-M04 through public versioned ports;
  no ORM, repository, infrastructure type or store client crosses the boundary.
- [x] **Explicit data ownership**: M01 owns no business schema or migration. Request state is
  ephemeral; cursor payloads are signed, not persisted; audit durability belongs to the audit owner.
- [x] **Secure/recoverable operation**: verified principal, tenant checks, bounded deadlines/retry,
  tamper-evident cursors, safe errors, mandatory audit acknowledgement for allowed releases and
  disabled cache are designed.
- [x] **Evidence before claims**: CP01 fake evidence cannot promote CP02/CP06; every capability is
  tied to producer/consumer and checkpoint state.

### Post-design re-evaluation

PASS for planning. No constitutional exception is required. Cross-owner contract gaps are isolated
behind ports and capability gates; this plan does not edit another owner's internals or claim their
acceptance. L4-CP00 remains a review gate and L4-CP01 cannot release business content. Graph remains
disabled until the L3-M03/L3-M04 selector compatibility decision and real CP04 evidence exist.

## Technical context

**Language/runtime**: Python 3.12.11; Pydantic 2.13.5; FastAPI 0.141.1; cryptography 50.0.2;
pytest 9.1.1; jsonschema 4.25.1; ruff 0.16.6; mypy 2.3.1. No new dependency.

**Storage/migration namespace**: none for M01 V1. M01 owns ephemeral orchestration values only.
Cursor authenticity uses a file/reference-based secret injected through a codec port. Audit
durability and rate-limit counters stay behind owner-provided ports; introducing M01 persistence
requires a separate plan amendment and migration namespace decision.

**External systems and module contracts**:

- server identity adapter -> verified-principal projection;
- L4-M08 -> PRE/POST/revalidation and authorized query context;
- L3-M04 -> DRAFT V1 head/receipt/eligibility authority;
- L4-M02 -> bounded retrieval plan with REQUIRED/OPTIONAL branches;
- L4-M03-M06 -> typed retrieval outcomes through their public contracts;
- L4-M07 -> composed result/evidence associations;
- audit owner -> acknowledged, allowlisted metadata event;
- rate/quota owner -> principal and organization reservation/decision;
- REST V1 is the only initial transport. Internal/MCP adapters are not implemented by this plan.

**V1 boundary budget candidates for CP00 owner approval**:

- HTTP request body maximum 64 KiB; `text_query` maximum 8 KiB UTF-8;
- 1-16 unique scopes; 1-20 `top_k`; 1-100 `page_size`;
- client deadline is required and may be at most 30 seconds from receipt; the planned operational
  target is 5 seconds, but there is no implicit contract default;
- public response maximum 1 MiB after serialization; over-budget composition fails safely rather
  than truncating evidence associations;
- cursor maximum 4096 characters and maximum lifetime 15 minutes, additionally bounded by policy/
  snapshot eligibility;
- candidate configurable PoC quotas are 60 requests/minute per principal and 300/minute per
  organization, with denial mapped to `RATE_LIMITED`; operations/security must approve or replace
  these values at CP00 and production values again at CP06;
- no more than one whole-request retry after a transient pin/eligibility race, inside the original
  deadline; authentication, authorization, checksum, policy and cursor failures are never retried.

**Compatibility strategy**:

- M01 V1 contracts reject unknown fields and unknown major/schema versions.
- Additive optional V1 fields require JSON Schema, runtime and consumer tests. Meaning changes to
  status, policy, score, locator or cursor binding require V2.
- Transport errors reuse the shared `ErrorEnvelope` field semantics and uppercase underscore code
  grammar; `SafeErrorV1` is the M01 schema name, not an incompatible second envelope.
- `SnapshotBindingV1` is an M01 immutable application value built only from an eligible L3-M04
  result. Each retriever owns translation into its public selector. Incompatible modalities stay
  disabled; no universal private selector or direct head-table read is introduced.
- CP02 uses curated and lineage paths whose V1 fields can be bound and contract-tested. Graph is
  gated until its current-token contract is reconciled by the owning producers/consumers.

**Open technical unknowns**: none inside M01 after Phase 0. The plan records bounded candidate
defaults; owner approval is an explicit CP00 gate, not an unresolved implementation choice or a
claim that operations/security already accepted the values. Cross-owner contract acceptance remains
an explicit checkpoint prerequisite.

## Key technical decisions

1. One `ExecuteKnowledgeQuery` application use case owns the lifecycle and is invoked by every
   future transport.
2. The principal port returns server-owned identity; request organization is comparison data only.
3. PRE must complete before head resolution. A call recorder in tests makes this ordering observable.
4. One immutable `SnapshotSet` contains one exact binding per ordered scope. Dependency responses
   that do not match it are rejected rather than repaired.
5. M02 owns plan/branch classification. M01 executes only declared branches and never changes
   REQUIRED to OPTIONAL after failure.
6. The orchestration state machine is in memory and monotonic. Late/cancelled branch results cannot
   mutate a terminal attempt.
7. POST and eligibility/policy revalidation occur after composition and before audit/release.
8. Allowed content is released only after the required audit event is acknowledged. Denied requests
   remain denied if audit is unavailable and emit a body-free operational failure metric/log.
9. The shared error envelope is reused with allowlisted M01 codes and a single mapping table.
10. Cursor claims bind organization, principal, purpose, policy checksum, canonical request hash,
    complete snapshot-set root, position and expiry; signing uses an injected secret reference.
11. Rate/quota is an inbound port decision before PRE/head work. M01 does not own durable counters.
12. Capability is a projection of registered port readiness plus accepted contract/checkpoint state,
    not importability or unit-test success.
13. Cache is absent in V1. Any cache introduction requires a plan/ADR covering isolation and revoke
    invalidation.
14. M01 contracts carry typed opaque result projections. M01 validates envelope identity and
    evidence association but does not define retriever/composer internal algorithms.

## Concrete structure

```text
src/data_platform/layer4/unified_access/
├── __init__.py
├── README.md
├── composition.py
├── domain/
│   ├── errors.py
│   ├── limits.py
│   ├── requests.py
│   ├── snapshots.py
│   ├── outcomes.py
│   └── lifecycle.py
├── application/
│   ├── execute_query.py
│   ├── capability.py
│   └── mapping.py
├── ports/
│   ├── identity.py
│   ├── policy.py
│   ├── heads.py
│   ├── planner.py
│   ├── retrievers.py
│   ├── composer.py
│   ├── audit.py
│   ├── quota.py
│   ├── cursor.py
│   └── runtime.py
├── public/v1/
│   ├── common.py
│   ├── query.py
│   ├── response.py
│   ├── errors.py
│   ├── capability.py
│   └── audit.py
├── infrastructure/
│   ├── identity.py
│   ├── m04_heads.py
│   ├── cursor_codec.py
│   ├── audit.py
│   └── quota.py
└── transport/rest.py

tests/layer4/{unit,contract,integration,security,architecture,e2e,performance}/unified_access/
specs/018-l4-m01-unified-access/{plan.md,research.md,data-model.md,contracts/,quickstart.md,traceability.md}
integration/layer4/{contract-registry.md,checkpoints.md,evidence/CP00,evidence/CP01,evidence/CP02,evidence/CP06}
```

Bootstrap, shared error registration and architecture checks receive additive wiring only. Other
Layer 4 owners later implement their own packages and public contracts; M01 consumes them through
ports without importing their domain/application/infrastructure code.

## Design artifacts

- [research.md](research.md): resolved M01 decisions, rationale and rejected alternatives.
- [data-model.md](data-model.md): ephemeral entities, invariants and lifecycle transitions.
- [contracts/](contracts/): DRAFT V1 JSON Schemas, examples and REST OpenAPI candidate.
- [quickstart.md](quickstart.md): reproducible CP00/01/02/06 validation lanes.
- [traceability.md](traceability.md): FR/AC -> planned code -> tests -> evidence/checkpoint.

## Delivery sequence

1. Register DRAFT M01 schemas/examples and approve error/limit/compatibility decisions at CP00.
2. Add Layer 4 architecture rules and framework-free domain limits, snapshot, outcome and lifecycle.
3. Define application ports for identity, M08, M04, M02-M07, audit, quota, cursor and clock.
4. Implement `ExecuteKnowledgeQuery` with deterministic call ordering and all-fake CP01 lane.
5. Implement safe error/status/capability mapping, cursor codec adapter and REST V1 adapter.
6. Add unit, contract, architecture and security suites for validation, zero-call denial, masking,
   deadlines, cursor tampering, audit failure and deterministic replay.
7. Record CP01 local evidence; keep business response and all real capabilities disabled.
8. After L4-M08 contract acceptance, replace only the policy fake with its public adapter.
9. After L3-M01/L3-M04 and M02/M03/M06/M07 contracts are accepted, add CP02 structured+lineage
   adapters and producer-consumer/integration tests.
10. Add vector/graph and additional transports only after their separate owning specs/gates; update
    M01 capability projection and parity tests without moving their algorithms into M01.
11. Run CP06 real-target security, recovery, audit and performance lanes on one immutable SHA before
    enabling ingress beyond the accepted modes.

## Risks and rollback

- **Policy owner unavailable**: CP01 uses a reviewed fake only; runtime business ingress remains off.
- **Snapshot contract drift**: reject the modality and report unavailable; never read current tables
  or synthesize a token.
- **Midflight revoke**: discard composition, fail closed or retry the whole request once; never patch
  one branch.
- **Audit outage**: withhold allowed response; denied responses stay denied. Never copy request/body
  into fallback logs.
- **Cursor key loss/rotation**: reject old cursors with safe code; no data mutation or page mixing.
- **Quota service unavailable**: fail closed before expensive work for public ingress; local contract
  tests use deterministic fake decisions.
- **Response-size miss**: return safe budget error; never truncate facts away from citations.
- **Performance miss**: keep correctness/security gates and record CP06 failure; do not increase
  unbounded limits.
- **Module rollback**: disable M01 ingress/capabilities through server configuration; retain Layer 3
  heads/projections and audit-owner data; no Layer 3 rollback or deletion is performed by M01.
- **Contract rollback**: retain accepted V1; deploy additive fixes or V2. Do not weaken validation or
  authorization to restore service.
