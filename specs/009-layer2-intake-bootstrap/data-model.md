# Data Model — F008 Layer 2 Intake Bootstrap

**Owner**: `data_platform.layer2` (module L2-M01)

**Operational schema**: `layer2_processing`

**Migration namespace**: `public.alembic_version_layer2`, initial head `f008_0001`,
**không** revise `f007_0007`

**External systems**: F007 ProcessingPlan + `layer1.asset.published` **read-only** via
public DTO / outbox sink. F008 không ghi Layer 1, không gọi catalog, không kết nối CRM.

## 1. Aggregate Overview

```text
Consume (no rewrite):
  layer1.asset.published v1.0
  ProcessingPlanView v1.0 (exact processing_plan_id + version)

Own:
  IntakePolicy (file snapshot)
  ReaderDirectory (file snapshot)
  InboxEvent
  ProcessingRun
  WorkflowSnapshot          # immutable after PLANNED
  StepRun?                  # one PLANNED structured step if created
  Layer2OutboxCommand       # PENDING extraction command for F009; not executed
```

## 2. IntakePolicy

Versioned JSON `intake-policy-f008-v1`.

```text
policy_version
allow_trust_states = [VERIFIED]
queue_plan_statuses = [READY]
allowed_source_types = [POSTGRESQL]
allowed_asset_types = [TABLE, VIEW]
allowed_processors = [STRUCTURED_EXTRACTION]
unsupported_processors = [DOCUMENT_EXTRACTION, API_EXTRACTION, MCP_RETRIEVAL]
max_plan_read_attempts = platform default
event_hash_algorithm = sha256-jcs-f008-event-v1
```

Processor bị policy thu hồi sau này → intake mới `L2_PROCESSOR_REVOKED`; snapshot cũ
không đổi.

## 3. InboxEvent

Một lần nhận delivery. Unique `(tenant_id, event_id)`.

| Field | Rule |
| --- | --- |
| `inbox_id` | UUID |
| `tenant_id` | Isolation key |
| `event_id` | From event |
| `event_type` | Must be `layer1.asset.published` |
| `schema_version` | Must be `1.0` |
| `payload_sha256` | 64 hex; canonical event JSON |
| `correlation_id` | Copied; not unique |
| `processing_plan_id`, `processing_plan_version` | From event when parseable |
| `status` | `RECEIVED` / `ACCEPTED` / `DEDUPLICATED` / `REJECTED` / `FAILED` |
| `run_id` | Set when linked to effective run |
| `error_code` | Redacted domain code |
| `attempt_count` | Delivery/plan-read attempts observed |
| `received_at`, `updated_at` | UTC |

Cùng `event_id` khác `payload_sha256` → không overwrite payload; `L2_IDEMPOTENCY_CONFLICT`.

## 4. ProcessingRun

Effective intake unit. Unique hiệu lực
`(tenant_id, processing_plan_id, processing_plan_version)`.

| Field | Rule |
| --- | --- |
| `run_id` | UUID |
| `tenant_id` | Must match event and plan |
| `origin_event_id` | First event that created the run |
| `processing_plan_id`, `processing_plan_version` | Exact |
| `plan_fingerprint` | From plan; `^[a-f0-9]{64}$` |
| `asset_id`, `asset_version`, `asset_type` | From plan after reconciliation |
| `source_id`, `source_type` | From plan |
| `route` | `STRUCTURED_EXTRACTION` when queued |
| `status` | See transitions |
| `correlation_id` | From creating event (keep even if later duplicate events differ — first wins) |
| `workflow_snapshot_id` | Set at PLANNED |
| `error_code` | On BLOCKED/FAILED |
| `created_at`, `updated_at` | UTC |

**Transitions (F008)**

```text
(valid accept) → RECEIVED → VALIDATING → PLANNED → QUEUED
(policy/identity) → … → BLOCKED
(internal after persist failure classified) → FAILED
QUEUED ↛ RUNNING                 # F008 MUST NOT
terminal BLOCKED/FAILED/QUEUED   # QUEUED is intake-complete, not Layer 2 terminal forever
CANCELLED                        # allowed in model; no public cancel P1
```

`QUEUED` là **kết thúc intake**. F009 mới được `RUNNING`. Domain cấm transition `RUNNING`
trong F008 use cases.

Duplicate semantic insert → existing run; new inbox `DEDUPLICATED`.

## 5. WorkflowSnapshot

Immutable sau `PLANNED`. Unique `(tenant_id, run_id)` one row.

Tối thiểu:

- `run_id`, `origin_event_id`
- `processing_plan_id`, `processing_plan_version`, `plan_fingerprint`
- `asset_id`, `asset_version`, `asset_type`
- `route`, `recommended_processors` (copy)
- `workflow_definition_version` (`intake-workflow-f008-v1`)
- `policy_version` (`intake-policy-f008-v1`)
- `correlation_id`
- `created_at`
- opaque `raw_reference` optional copy — never treated as secret_ref usable

MUST NOT chứa password/token/credential keys. Updates forbidden; config change sau này
tạo snapshot mới chỉ trên **run mới**.

## 6. StepRun (optional P1)

Nếu tạo: một bước `STRUCTURED_EXTRACTION`, status `PLANNED` hoặc `QUEUED`, không
`RUNNING`. Unique `(tenant_id, run_id, step_key)`.

## 7. Layer2OutboxCommand

Sau QUEUED: một command `enqueue_structured_extraction` reference-only
(`run_id`, tenant, correlation, route). State `PENDING`. F008 MUST NOT `send_task`
extractor. Unique `(tenant_id, run_id, command_type)` để redelivery không nhân bản
logical command.

## 8. Identity reconciliation (domain)

Trước PLANNED, event vs plan MUST:

| Check | Error |
| --- | --- |
| extra event fields / bad type / naive time / bad producer | `L2_CONTRACT_INVALID` |
| schema ≠ `1.0` | `L2_SCHEMA_VERSION_UNSUPPORTED` |
| tenant | `L2_TENANT_MISMATCH` |
| asset_id | `L2_ASSET_ID_MISMATCH` |
| asset_version | `L2_ASSET_VERSION_MISMATCH` |
| processing_plan_id/version | `L2_PLAN_VERSION_MISMATCH` (version) / contract invalid (id) |
| catalog_ref vs catalog_fqn | `L2_CATALOG_REFERENCE_MISMATCH` |
| trust_state event ≠ plan | `L2_CONTRACT_INVALID` |
| trust ≠ VERIFIED (both match) | `L2_TRUST_STATE_BLOCKED` |
| plan status not READY | `L2_PLAN_NOT_READY` |
| fingerprint format | `L2_PLAN_FINGERPRINT_INVALID` |
| no P1 processor | `L2_PROCESSOR_UNSUPPORTED` |
| plan missing | `L2_PLAN_NOT_FOUND` |
| plan read timeout/503 | `L2_PLAN_READ_UNAVAILABLE` (transient) |

## 9. Retention / audit

Reuse platform audit for security mismatch (`L2_IDEMPOTENCY_CONFLICT`). Không log full
event/plan. Inbox giữ hash + ids.

## 10. Migration notes for `/tasks`

Tables (names illustrative for implementers; exact ORM in tasks):

- `inbox_events`
- `processing_runs`
- `workflow_snapshots`
- `step_runs` (nếu slice tạo bước)
- `outbox_commands`

Indexes: tenant+event_id unique; tenant+plan id+version unique on runs; tenant+run_id
on snapshots.
