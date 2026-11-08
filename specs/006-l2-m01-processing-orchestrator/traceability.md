# Traceability — L2-M01 Processing Workflow Orchestrator

**Status**: Implemented for local verification; CP-L2-01 remains IN PROGRESS  
**Date**: 2026-10-26

The paths below are implemented and locally exercised. The authoritative result record is
`integration/layer2/evidence/cp-l2-01-processing-orchestrator-2026-10-26.md`. `CP-L2-00` remains
the prerequisite bridge; PostgreSQL and real-transport blockers keep `CP-L2-01` from PASS.

## Business requirements

| Requirement | Design / contract | Implemented verification | Gate |
| --- | --- | --- | --- |
| L2-M01-BR01 | Canonical intake flow; L1 public envelope only | contract source/import scan and canonical fixture | CP-L2-00/01 |
| L2-M01-BR02 | Intake version registry/quarantine | unknown-major/minor compatibility cases | CP-L2-01 |
| L2-M01-BR03 | Intake binding validator | organization/source/config/manifest/adapter mismatch matrix | CP-L2-01 |
| L2-M01-BR04 | Reference intake/dispatch guards | inactive, expired, missing-capability fixtures | CP-L2-01 |
| L2-M01-BR05 | Snapshot asset validation | empty, ineligible, duplicate/conflicting asset cases | CP-L2-01 |
| L2-M01-BR06 | Route policy and supported kinds/MIME | MongoDB, PDF, DOCX, TXT plus unsupported cases | CP-L2-01 |
| L2-M01-BR07 | Semantic key v1 algorithm | golden vectors and collision/binding variations | CP-L2-01 |
| L2-M01-BR08 | Inbox + semantic unique constraints | 100 redeliveries and concurrent intake | CP-L2-01 |
| L2-M01-BR09 | Sealed snapshot/checksum model | policy mutation and persistence reload tests | CP-L2-01 |
| L2-M01-BR10 | Snapshot route builder | exact M02/M03 → M04 graph assertions | CP-L2-01 |
| L2-M01-BR11 | Conditional nodes/rules in snapshot | artifact-kind branch permutation tests | CP-L2-02 |
| L2-M01-BR12 | M08 gate edges | premature-dispatch rejection and gate-success cases | CP-L2-02 |
| L2-M01-BR13 | Reference-only decisions/messages | payload canaries and architecture scan | CP-L2-01/02 |
| L2-M01-BR14 | Run/step revisions | concurrent compare-and-set winner/conflict tests | CP-L2-01 |
| L2-M01-BR15 | Lease/fencing model | expiry race and stale-token no-op tests | CP-L2-01 |
| L2-M01-BR16 | Command identity/effect-key algorithm | retry/recovery golden vectors | CP-L2-01 |
| L2-M01-BR17 | Effect receipt link | crash-after-effect/lost-ack recovery matrix | CP-L2-01 |
| L2-M01-BR18 | Pause/resume state machine | checkpoint pause and same-snapshot resume tests | CP-L2-01 |
| L2-M01-BR19 | Cancel state machine | zero-new-command and stale-worker tests | CP-L2-01 |
| L2-M01-BR20 | Replay lineage/effect reuse | terminal replay and changed-input rejection | CP-L2-01 |
| L2-M01-BR21 | Snapshot budget/deadline | attempt, total-budget and deadline boundaries | CP-L2-01 |
| L2-M01-BR22 | Revocation status policy | pre-dispatch expiry and downstream revoke cases | CP-L2-01 |
| L2-M01-BR23 | Control command inbox | 100 redeliveries and same-ID/different-digest conflict | CP-L2-01 |

## Non-functional requirements

| Requirement | Design / contract | Implemented verification | Gate |
| --- | --- | --- | --- |
| L2-M01-NFR01 | Tenant-first keys/repositories/contracts | cross-organization matrix for every ingress/query | CP-L2-01 |
| L2-M01-NFR02 | Strict allowlist schemas and safe sinks | secret/content canaries in DB/message/log/audit/projection | CP-L2-01 |
| L2-M01-NFR03 | PostgreSQL authoritative state/inbox/outbox | restart at each transaction boundary | CP-L2-01 |
| L2-M01-NFR04 | Snapshotted bounded retry policy | retry count/backoff/deadline property tests | CP-L2-01 |
| L2-M01-NFR05 | Revision + fencing | concurrent control/status/lease race tests | CP-L2-01 |
| L2-M01-NFR06 | Append-only decision/audit | correlation/causation completeness and redaction | CP-L2-01 |
| L2-M01-NFR07 | 1,000-asset reference budget | repeatable bounded performance test, p99 ≤5 s | CP-L2-01 |
| L2-M01-NFR08 | Recovery scan/lease index | recovery within one configured interval | CP-L2-01 |
| L2-M01-NFR09 | Reviewed schemas/drift gate | JSON Schema/Pydantic generation and consumer fixtures | CP-L2-01/02 |

## Acceptance requirements

| Requirement | Primary implemented test | Evidence target |
| --- | --- | --- |
| L2-M01-AC01 | `test_manifest_redelivery_creates_one_original_run` | CP-L2-01 intake report |
| L2-M01-AC02 | `test_mongodb_snapshot_routes_m02_then_m04` | CP-L2-01 DAG fixture |
| L2-M01-AC03 | `test_drive_snapshots_route_supported_files_via_m03` | CP-L2-01 DAG fixture |
| L2-M01-AC04 | `test_sealed_snapshot_ignores_default_policy_change` | snapshot checksum evidence |
| L2-M01-AC05 | crash-boundary parametrized recovery matrix | recovery/effect report |
| L2-M01-AC06 | `test_cancel_emits_no_new_commands` | control/recovery report |
| L2-M01-AC07 | `test_replay_new_identity_reuses_effects_and_snapshot` | replay lineage report |
| L2-M01-AC08 | invalid intake matrix | quarantine/zero-dispatch report |
| L2-M01-AC09 | `test_pause_checkpoint_resume_preserves_success` | control/recovery report |
| L2-M01-AC10 | fencing race test with expired/current workers | concurrency report |
| L2-M01-AC11 | architecture/import/SQL access checks | architecture evidence |
| L2-M01-AC12 | contract payload/secret negative schemas and canaries | security report |
| L2-M01-AC13 | M08 dependency and no-quality-decision tests | CP-L2-02 boundary report |
| L2-M01-AC14 | error-class/state-path matrix | failure policy report |
| L2-M01-AC15 | control redelivery/conflict matrix | command idempotency report |

## Contract traceability

| Contract | Runtime owner target | Producer fixture | Consumer fixture | Status |
| --- | --- | --- | --- | --- |
| Canonical L1 manifest event | L1 public v1 (unchanged) | `integration/layer1/fixtures/l1-manifest-published-producer-v1.json` | M01 intake contract test | BASELINE prerequisite |
| `ManifestIntakeReceiptV1` | `processing_workflow.public.v1` | M01 accepted/duplicate/quarantine fixtures | delivery/operations fixture | DRAFT |
| `ProcessingStepCommandV1` | `processing_workflow.public.v1` | M01 route fixtures | M02…M08 protocol consumers | DRAFT |
| `ProcessingStepStatusV1` | `processing_workflow.public.v1` | M02…M08 protocol consumers | M01 fenced-status tests | DRAFT |
| `WorkflowControlCommandV1` | `processing_workflow.public.v1` | authorized control fixture | M01 command inbox tests | DRAFT |
| `ProcessingRunStatusV1` | `processing_workflow.public.v1` | M01 query fixture | operations/L5 fixture | DRAFT |

## Evidence disposition

- `integration/layer2/evidence/cp-l2-01-processing-orchestrator-2026-10-26.md` records the local
  results and remaining blockers; it intentionally does not mark CP-L2-01 PASS.
- `integration/layer2/evidence/cp-l2-02-m04-boundary-<date>.md` only after M04-owned compatibility
  is executable.
- Updates to `integration/layer2/contract-registry.md`, `checkpoints.md` and top-level
  `traceability.md` must reflect actual maturity/results, never this plan alone.

## P2 integration delta (2026-11-08)

- Full-pipeline policy selection, exact M06→M07 dependency, one run-level M08 gate, conditional
  dispatcher routes and structured readiness are implemented and locally verified.
- The default process remains the immutable M01–M05 policy when any M06–M08 binding is absent.
  A partially composed owner reports `REGISTERED_NOT_READY` and receives no workflow command.
- `FINAL_PUBLISH` cannot terminalize successfully without an M08 `FINAL_MANIFEST` artifact.
- Real owner command adapters and API→broker→separate-worker→PostgreSQL execution remain blocked
  configuration/evidence. Therefore CP-L2-01/02 and final publication status are unchanged.

## P4 integration delta (2026-11-08)

- M01 has a public-contract consumer that rejects completion unless M08 returns the exact
  authoritative PUBLISHED manifest binding and receipt-set root for the same run/generation.
- The consumer is locally verified through the encrypted durable publication bridge. Real broker
  registration and persistence into the M01 workflow UoW remain BLOCKED and are not counted LIVE.
