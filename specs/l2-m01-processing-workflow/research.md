<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - M05–M08 chạy qua cổng thủ công và REPLAY (thiết kế ban đầu thiên về tự động liên tục).
> - Thêm chính sách `thesis-m01-m08-v1`, cohort đa nguồn cho M05 và xóa dòng đời xử lý.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research — L2-M01 Processing Workflow Orchestrator

**Date**: 2026-10-26  
**Status**: Complete; no unresolved clarification remains.

## R01 — Module ownership and package boundary

**Decision**: `data_platform.layer2_processing.m01_processing_workflow` is the only business owner. Layer 2
composition wires public ports; foundation/shared and other modules contain no M01 policy.

**Rationale**: This follows the Constitution's one-module-per-spec rule and prevents orchestration
state from leaking into generic Layer 2 helpers or downstream modules.

**Alternatives considered**: generic `layer2.workflow` shared service (ambiguous owner); place intake
in M02/M03 (duplicates dedupe and control); external microservice (outside modular-monolith baseline).

## R02 — Authoritative execution state

**Decision**: PostgreSQL M01-owned rows are authoritative. Celery/Redis is an at-least-once wake-up
and delivery transport only; every delivery rechecks durable state.

**Rationale**: Inbox dedupe, revision conflicts, leases, recovery, cancel and replay require one
durable authority. Broker acknowledgement cannot prove that orchestration state or an external
effect committed.

**Alternatives considered**: broker state as authority (lost-ack ambiguity); Redis locks/state
(split authority); long transaction across worker I/O (lock exhaustion and poor recovery).

## R03 — Intake identity and deduplication

**Decision**: Keep two keys: transport identity `(organization_id, event_id)` plus payload digest,
and semantic identity derived from contract major, organization, source, config version, manifest
ID and manifest version. Only one ORIGINAL run may use a semantic key; replay is explicit lineage.

**Rationale**: The transport key catches exact redelivery and ID collision. The semantic key catches
equivalent publication events with different delivery IDs without tying identity to an expiring
reference or broker behavior.

**Alternatives considered**: `event_id` only (duplicate run for equivalent publication); include
`reference_id` (reference rotation changes business identity); content checksum only (insufficient
tenant/source binding).

## R04 — Transactional intake and dispatch

**Decision**: Intake outcome/run/snapshot/steps/audit/outbox intent commit atomically. A separate
dispatcher publishes validated JSON and marks delivery. Step transitions that produce commands use
the same outbox pattern.

**Rationale**: This closes both “state committed but message lost” and “message published but state
lost” windows while accepting redelivery as normal.

**Alternatives considered**: direct publish after commit (lost command); publish before commit
(orphan command); distributed transaction with broker (unnecessary and brittle).

## R05 — Immutable workflow snapshot

**Decision**: Resolve a versioned orchestration policy once, materialize the complete allowed
node/edge set and conditional activation rules, canonicalize it and seal it with SHA-256 before
`RUNNING`. Runtime activation changes step state only, never the snapshot.

**Rationale**: It reconciles post-M04 conditional routing with the requirement that policy changes
cannot change an active/resumed/replayed workflow.

**Alternatives considered**: rebuild DAG at each status (policy drift); add nodes dynamically
(snapshot mutation); snapshot only a policy ID (external policy could be edited).

## R06 — Optimistic concurrency, leases and fencing

**Decision**: Runs and steps carry monotonic revisions. Every claimed attempt increments a
monotonic fencing token and gets a bounded lease. Mutations require expected revision; worker
status requires the current token.

**Rationale**: Revisions resolve control/status races; fencing prevents an expired worker from
committing after recovery has reassigned the step.

**Alternatives considered**: process mutex (not restart-safe); lease without token (stale completion
can win); database lock held through external work (unbounded contention).

## R07 — Effect idempotency and replay

**Decision**: Separate command ID, attempt and semantic effect key. Delivery retry keeps all three;
a recovered attempt may change command/attempt but keeps effect key. Consumers return an immutable
effect receipt for the key. Replay creates new run/step IDs but reuses snapshot and effect keys.

**Rationale**: Exactly-once transport is unavailable. Stable semantic effects plus durable receipts
handle lost acknowledgement and crash after external I/O without duplicate business work.

**Alternatives considered**: effect key includes run ID (replay duplicates effects); command ID as
effect identity (new attempt duplicates); M01 distributed transaction over consumer storage
(violates module ownership).

## R08 — Public contract placement and payload boundary

**Decision**: M01-owned contracts live at `processing_workflow.public.v1`; Pydantic runtime models
and generated JSON Schema must match reviewed schemas in `contracts/`. They reference canonical L1
contracts and Layer 2 foundation references. Commands/statuses use only IDs, safe metadata,
references, checksums, checkpoints and evidence.

**Rationale**: Other modules need a stable public surface, while raw MongoDB records, Drive bytes,
extracted text and secrets must never enter M01 state or messaging.

**Alternatives considered**: place contracts in generic Layer 2 contracts (steals M01 ownership);
copy L1 DTOs (contract drift); opaque arbitrary metadata maps (payload leak and weak validation).

## R09 — Downstream integration before module implementations

**Decision**: Use shared producer/consumer contract fixtures and deterministic protocol consumers
for M02/M03/M04/M08 during M01 verification. These validate DAG and recovery but contain no provider
read or business algorithm. Global runtime remains gated.

**Rationale**: M01 can prove its protocol without impersonating downstream ownership. CP-L2-02
cannot pass until the separately specified M04 public artifact contract is executable.

**Alternatives considered**: implement placeholder downstream success services (false completion);
wait for all modules before testing M01 (delays contract feedback); have M01 perform the work
(boundary violation).

## R10 — Persistence model and migration

**Decision**: Add one forward revision `l2m01_0001_processing_workflow` to the independent
`layer2_processing` chain. Tables use `m01_` prefixes, explicit organization keys, foreign keys,
unique constraints and append-only decision/audit records.

**Rationale**: Prefix plus schema/version-table isolation makes ownership executable and supports
fresh/upgrade verification without reviving legacy Layer 2 migrations.

**Alternatives considered**: reuse Layer 1 schema (cross-layer ownership); generic shared workflow
tables (future modules can write M01 state); import legacy migrations (forbidden baseline).

## R11 — Control command semantics

**Decision**: Pause/resume/cancel/replay enter through one versioned command contract, durable
command inbox and expected run revision. Same command ID/digest returns prior outcome; identity with
different content is quarantined.

**Rationale**: Operator retries and lost responses must not repeat control effects, and concurrent
controls must have one deterministic winner.

**Alternatives considered**: direct mutable flags (no audit/idempotency); separate unversioned
endpoints as domain inputs (surface-specific behavior); last-write-wins (unsafe races).

## R12 — Reference expiry and revocation

**Decision**: Validate embedded reference at intake. Recheck its time validity before dispatching
M02/M03. During execution, accept `REFERENCE_REVOKED` only through versioned downstream status;
quarantine the affected run and never query or substitute Layer 1 state.

**Rationale**: This remains fail closed while preserving the single canonical Layer 1 intake and
the prohibition on Layer 1 internal/table access.

**Alternatives considered**: poll Layer 1 tables/API (hidden dependency); continue with an expired
reference (security violation); mutate snapshot with a replacement reference (breaks immutability).

## R13 — Retention and semantic tombstones

**Decision**: Detailed delivery/audit retention is policy-controlled, but compact semantic intake
keys and original-run lineage are retained for the platform lifetime unless an explicit archival
migration preserves uniqueness. Cleanup cannot make an old publication eligible as new.

**Rationale**: Deleting the only uniqueness record would violate “one original run per semantic
publication” when an old event is redelivered.

**Alternatives considered**: time-based delete of all inbox rows (duplicates after expiry); broker
retention as dedupe limit (transport-dependent); indefinite full payload retention (unnecessary).

## R14 — Activation and migration composition

**Decision**: Build a module-local composition and worker registration behind `CP-L2-00` plus an
explicit M01 runtime capability. Do not import it from global bootstrap or add its queue to the
global worker until CP-L2-01 evidence is approved. Likewise, do not add Layer 2 to the global
ordered migration runner before the rollout gate.

**Rationale**: Code and migration may be testable without making an incomplete consumer live.

**Alternatives considered**: auto-enable because CP-L2-00 is locally PASS (confuses bridge with M01
readiness); feature flag with permissive default (fail-open); no composition gate (accidental mount).

## R15 — Reference workload and verification budget

**Decision**: The bounded performance fixture contains 1,000 assets and at most seven declared
nodes per asset. Intake target is 99% within five seconds excluding downstream execution; run/step
queries page at no more than 200 items. Full load/chaos remains deferred.

**Rationale**: This is measurable, aligns with the spec's five-second outcome and prevents
unbounded DAG creation while respecting the business-logic-first profile.

**Alternatives considered**: no bound (resource exhaustion); production-scale load gate now
(outside profile); silently truncate assets (data loss).
