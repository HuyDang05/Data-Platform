# Data Model — L2-M01 Processing Workflow Orchestrator

**Status**: Phase 1 design  
**Owner**: L2-M01  
**Schema**: `layer2_processing`  
**Table prefix**: `m01_`

All records carry `organization_id`. Cross-organization foreign-key resolution is forbidden;
repository operations always bind organization plus entity identity. Business payload, source
documents, file bytes, extracted text, normalized records, embeddings and secrets are not fields
in this model.

## Aggregate boundaries

### ProcessingRun aggregate

The aggregate root is `ProcessingRun`. It owns the run state, one immutable snapshot identity,
materialized `StepRun` state, control outcomes and orchestration decisions. Inbox deliveries and
outbox entries coordinate with the aggregate transactionally but have independent retention.

### Intake aggregate

`InboxRecord` plus `SemanticIntakeKey` owns acceptance/quarantine and the one-original-run rule. It
does not own Layer 1 manifest/reference content; it stores validated identities, versions and a
digest of the canonical event.

### Dispatch/effect aggregate

`CommandDelivery` owns durable publication state. `EffectReceiptLink` records a downstream receipt
for a semantic effect key. It never grants M01 write access to downstream module state.

## Entities and value objects

### InboxRecord — `m01_inbox_records`

| Field | Rule |
| --- | --- |
| `inbox_id` | UUIDv7 primary identity |
| `organization_id` | Required tenant key |
| `event_id` | Canonical L1 envelope ID |
| `event_type` / `event_version` / `schema_version` | Registered versions only |
| `payload_digest` | SHA-256 over canonical envelope; no payload retained in this row |
| `semantic_intake_key` | SHA-256 derived by the v1 algorithm |
| `delivery_count` | Monotonic; starts at 1 |
| `first_received_at` / `last_received_at` | UTC timestamps |
| `outcome` | `ACCEPTED`, `DUPLICATE`, `QUARANTINED` |
| `reason_code` | Safe stable code; required for quarantine |
| `processing_run_id` | Original run when accepted/duplicate; otherwise null |
| `correlation_id` / `causation_id` | Copied from canonical envelope |

Constraints: unique `(organization_id, event_id)`; same key/different digest is an idempotency
conflict and cannot overwrite the row. Delivery count changes do not change the prior outcome.

### SemanticIntakeKey — `m01_semantic_intake_keys`

| Field | Rule |
| --- | --- |
| `organization_id` / `semantic_intake_key` | Composite primary identity |
| `contract_major` | `1` for current baseline |
| `source_id`, `config_version_id`, `manifest_id`, `manifest_version` | Exact canonical binding |
| `original_run_id` | Unique, immutable link when an original run exists |
| `created_at` | UTC |

This compact tombstone survives detailed inbox archival. It is never deleted by ordinary retention.

### ProcessingRun — `m01_processing_runs`

| Field | Rule |
| --- | --- |
| `run_id` | UUIDv7 primary identity |
| `organization_id` | Required tenant key |
| `run_kind` | `ORIGINAL` or `REPLAY` |
| `semantic_intake_key` | Required; original uniqueness enforced by intake key |
| `root_run_id` | Self for original; root original for replay |
| `replay_of_run_id` | Null for original; terminal prior run for replay |
| `source_id`, `config_version_id`, `manifest_id`, `manifest_version`, `reference_id` | Validated input binding |
| `snapshot_id` / `snapshot_checksum` | Required sealed snapshot |
| `state` | Run state enum below |
| `revision` | Monotonic optimistic concurrency value |
| `deadline_at` | UTC, immutable after sealing |
| `max_attempts_per_step` / `max_total_attempts` | Positive snapshot budgets |
| `attempts_consumed` | Monotonic and not above total budget |
| `terminal_reason_code` | Present only in terminal state when applicable |
| `created_at`, `started_at`, `paused_at`, `terminal_at`, `updated_at` | UTC lifecycle timestamps |
| `correlation_id` / `causation_id` | Required lineage |

Replay constraints: referenced run is same organization and terminal; replay snapshot checksum is
identical; replay cannot become the original for the semantic key.

### WorkflowSnapshot — `m01_workflow_snapshots`

| Field | Rule |
| --- | --- |
| `snapshot_id` | UUID primary identity |
| `organization_id` / `semantic_intake_key` | Required binding |
| `contract_version` | Snapshot schema version |
| `policy_id` / `policy_version` / `policy_checksum` | Exact resolved policy |
| `snapshot_checksum` | SHA-256 over canonical snapshot; immutable and unique per organization |
| `deadline_at`, retry/budget values | Frozen execution bounds |
| `sealed_at` | UTC; set once |

No update operation is exposed after `sealed_at`. Replay references the same snapshot rather than
copying mutable policy data.

### SnapshotAsset — `m01_snapshot_assets`

| Field | Rule |
| --- | --- |
| `snapshot_id`, `asset_key` | Composite identity |
| `asset_id`, `data_kind`, `mime_type`, `provider_version` | Canonical published metadata |
| `source_id`, `config_version_id`, `manifest_id/version`, `reference_id` | Exact L1 binding |
| `adapter_key/version/checksum` | Exact adapter pin |
| `provider_checksum` / `etag` | Optional safe provider metadata |
| `route` | `M02_M04` or `M03_M04` |

No raw asset content is stored.

### SnapshotNode — `m01_snapshot_nodes`

| Field | Rule |
| --- | --- |
| `snapshot_id`, `node_key` | Composite identity; deterministic per asset/stage |
| `asset_key` | Owning snapshot asset or gate scope |
| `target_module` | `L2-M02`…`L2-M08` |
| `operation` | Registered command operation |
| `activation_mode` | `ALWAYS`, `CONDITIONAL`, `GATE` |
| `activation_rule` | Versioned, allowlisted metadata predicate; null for `ALWAYS` |
| `effect_key_seed` | Canonical semantic input, excluding run/attempt identity |

### SnapshotEdge — `m01_snapshot_edges`

Composite identity `(snapshot_id, predecessor_node_key, successor_node_key)`. Both nodes belong to
the same snapshot. The graph must be acyclic; M08 gate nodes cannot have outgoing business edges.

### StepRun — `m01_step_runs`

| Field | Rule |
| --- | --- |
| `step_run_id` | UUIDv7 primary identity |
| `organization_id`, `run_id`, `snapshot_id`, `node_key` | Exact aggregate binding |
| `state` | Step state enum below |
| `revision` | Monotonic optimistic concurrency value |
| `attempt` / `fencing_token` | Monotonic; token increments on each claim |
| `lease_owner` / `lease_expires_at` | Null unless dispatched/running |
| `command_id` | Current attempt command identity |
| `semantic_effect_key` | Immutable across retries/replay for same intended effect |
| `checkpoint_reference_id` | Optional M01 checkpoint reference |
| `effect_receipt_id` | Optional immutable downstream receipt |
| `safe_reason_code` / `retryable` | Failure metadata without native details |
| `ready_at`, `started_at`, `terminal_at`, `updated_at` | UTC timestamps |

Unique `(run_id, node_key)`. A terminal step cannot change. Artifact/evidence references are kept in
child link tables to avoid JSON payload escape hatches.

### CheckpointReference — `m01_checkpoint_references`

| Field | Rule |
| --- | --- |
| `checkpoint_reference_id` | UUID primary identity |
| `organization_id`, `run_id`, `step_run_id` | Exact ownership |
| `owner_module` | Module that produced the opaque checkpoint |
| `checkpoint_version` | Required public version |
| `checkpoint_id` / `checksum_sha256` | Opaque immutable identity/integrity |
| `artifact_reference` | Optional immutable artifact ID/version/checksum only |
| `created_at` | UTC |

M01 stores no cursor body or provider data. The producing module resolves its own checkpoint.

### StepArtifactLink / StepEvidenceLink

Child records bind one `StepRun` to immutable Layer 2 foundation artifact/evidence references.
Unique identity prevents duplicate links. They contain only IDs, kind, version, checksum and URI
where permitted by the public foundation contract.

### ControlCommand — `m01_control_commands`

| Field | Rule |
| --- | --- |
| `organization_id`, `command_id` | Composite unique identity |
| `command_digest` | SHA-256 over canonical command |
| `run_id`, `action`, `expected_revision` | Required target/control |
| `actor_id`, `reason_code` | Safe authorization/audit context |
| `outcome`, `outcome_run_id`, `resulting_revision` | Immutable first result |
| `received_at`, `completed_at`, correlation/causation | Required evidence |

Same identity/digest returns this outcome. Same identity/different digest is quarantined.

### CommandDelivery — `m01_command_deliveries`

| Field | Rule |
| --- | --- |
| `delivery_id` | UUID primary identity |
| `organization_id`, `command_id`, `step_run_id` | Required identity |
| `command_version`, `command_digest` | Exact public message |
| `semantic_effect_key`, `attempt`, `fencing_token` | Recovery/idempotency binding |
| `state` | `PENDING`, `PUBLISHED`, `ACKNOWLEDGED`, `ABANDONED` |
| `publish_attempts`, `next_attempt_at`, `published_at`, `acknowledged_at` | Bounded delivery state |

Unique command ID; outbox workers may publish repeatedly but never create a second semantic effect.

### EffectReceiptLink — `m01_effect_receipt_links`

Unique `(organization_id, semantic_effect_key)`. Stores receipt ID, producer module, command ID,
artifact/evidence link identities, checksum and observed time. Same effect key/different receipt or
checksum is quarantined rather than overwritten.

### OrchestrationDecision — `m01_orchestration_decisions`

Append-only record: decision ID, organization/run/step, decision kind, expected/actual revision,
fencing token, snapshot/policy version, safe outcome/reason, actor/module, occurred time,
correlation/causation. It is the audit source for state changes; it stores no payload.

## Run state transitions

```text
PLANNED -> RUNNING | CANCEL_REQUESTED | QUARANTINED
RUNNING -> PAUSE_REQUESTED | CANCEL_REQUESTED | SUCCEEDED | FAILED | QUARANTINED
PAUSE_REQUESTED -> PAUSED | CANCEL_REQUESTED | FAILED | QUARANTINED
PAUSED -> RUNNING | CANCEL_REQUESTED | FAILED | QUARANTINED
CANCEL_REQUESTED -> CANCELLED | FAILED | QUARANTINED
SUCCEEDED | FAILED | CANCELLED | QUARANTINED -> terminal
```

Guards:

- `RUNNING` requires sealed snapshot and materialized steps.
- `PAUSED` requires no step with a current unfenced lease capable of committing new work.
- Accepted cancel prohibits activation or dispatch before `CANCELLED` is reached.
- `SUCCEEDED` requires M08 success and all activated predecessor steps successful.
- Deadline/budget exhaustion leads to `FAILED`; binding/reference/effect ambiguity leads to
  `QUARANTINED`.

## Step state transitions

```text
PENDING -> READY | SKIPPED | CANCELLED
READY -> DISPATCHED | CANCELLED | QUARANTINED
DISPATCHED -> RUNNING | RETRY_WAIT | SUCCEEDED | FAILED | CANCELLED | QUARANTINED
RUNNING -> RETRY_WAIT | SUCCEEDED | FAILED | CANCELLED | QUARANTINED
RETRY_WAIT -> READY | CANCELLED | FAILED | QUARANTINED
SUCCEEDED | SKIPPED | FAILED | CANCELLED | QUARANTINED -> terminal
```

Guards:

- `READY` requires all active predecessors successful and run in `RUNNING`.
- Conditional nodes become `SKIPPED` when their sealed rule evaluates false.
- `DISPATCHED` allocates command identity, attempt lease and fencing token atomically.
- Status token must equal current token; lower token is an audited no-op, higher token is invalid.
- `SUCCEEDED` requires effect receipt; output artifacts are required only when the target module's
  public contract declares them.
- Retry requires `retryable=true`, unexpired run deadline and remaining step/run budgets.

## Relationships

```text
SemanticIntakeKey 1 ── 1 original ProcessingRun
ProcessingRun     * ── 1 WorkflowSnapshot
ProcessingRun     1 ── * StepRun
WorkflowSnapshot  1 ── * SnapshotAsset
WorkflowSnapshot  1 ── * SnapshotNode
SnapshotNode      * ── * SnapshotNode through SnapshotEdge
StepRun           1 ── * CheckpointReference
StepRun           1 ── * CommandDelivery
StepRun           0..1 ── 1 EffectReceiptLink
ProcessingRun     1 ── * ControlCommand
ProcessingRun     1 ── * OrchestrationDecision
```

## Index and ownership requirements

- Tenant-first indexes for all run, step, inbox, control, delivery and decision queries.
- Partial unique index for original semantic intake identity; replay lineage is separately indexed.
- Ready/retry/lease-expiry indexes are bounded by state and time for worker claims.
- Outbox pending index is ordered by `next_attempt_at` and immutable command ID.
- No foreign key crosses `layer2_processing` into Layer 1 or another Layer 2 module.
- Only M01 repositories write `m01_*`; projections expose versioned values, never ORM rows.

## Migration and retention

`l2m01_0001_processing_workflow` creates only the schema-owned M01 objects and advances
`layer2_processing.alembic_version_layer2`. Verification covers empty database, repeated upgrade,
unknown head rejection and downgrade SQL review. Operational rollback is forward-only: disable
wiring and apply a corrective migration while preserving semantic keys, snapshots, lineage,
decisions and effect receipts.

Detailed inbox delivery and delivery-attempt history may be archived after the configured audit
window. Semantic keys, original-run lineage, snapshot checksums and effect receipt identities remain
available so cleanup cannot enable duplicate processing.
