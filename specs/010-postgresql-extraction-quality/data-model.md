# Data Model — F009 Structured Processing

**Owner**: `data_platform.layer2` (L2-M02 + normalization/quality P1)

**Operational schema**: `layer2_processing`

**Migration**: `f009_0002_structured_processing`, `down_revision = f008_0001`, version
table `public.alembic_version_layer2`. **Không** revise file `f008_0001`. **Không**
nhánh Alembic Layer 1.

**External**: CRM PostgreSQL **read-only** qua Layer 2 binding. MinIO via
`ArtifactStagingPort`. F008 inbox/run/snapshot/outbox command **tái sử dụng**.

## 1. Aggregate Overview

```text
Reuse F008:
  InboxEvent, ProcessingRun, WorkflowSnapshot (immutable),
  StepRun (step_key=STRUCTURED_EXTRACTION),
  Layer2OutboxCommand enqueue_structured_extraction

F009 owns:
  StructuredExtractionProfile (file snapshot)
  QualityPolicy / NormalizationRuleSet (file snapshot)
  SourceBindingReference (file; secret ngoài DB)
  AccessAttempt
  StepAttempt
  BatchCheckpoint
  ExtractedBatchManifest
  ArtifactManifest
  QualityReport (summary)
  QuarantineManifest (object store + summary counts in DB)
  StructuredProcessingManifest (object + summary)
  OutboxEvent layer2.structured_processing.completed
```

Không lưu full extracted/normalized rows trong JSONB operational.

## 2. StructuredExtractionProfile (file)

Versioned JSON, không credential.

Tối thiểu: `profile_id`, `profile_version`, tenant/source scope, database, schema,
object (`public.customer`), `asset_type=TABLE`, projection
`[id, name, email, profile, created_at]`, json_paths
`[profile.phone, profile.birth_date]`, cursor `id` `ASC`, schema fingerprint,
`batch_size=3` gold, max records/bytes/elapsed, statement timeout, ruleset version,
quality policy version, staging policy, sensitivity, allowed output fields, denied
objects (`audit_log`), optional `default_region` cho phone.

## 3. SourceBindingReference (file)

`binding_id`, `tenant_id`, `source_id`, allowlisted host/port/database, role alias
(`layer2_customer_reader`), `secret_alias` (không giá trị secret), object allowlist.

## 4. ProcessingRun extension

Giữ unique semantic F008 `(tenant_id, processing_plan_id, processing_plan_version)`.

Cột additive (logical):

| Field | Rule |
| --- | --- |
| `status` | Enum F009: F008 values + `RUNNING`, `RETRYING`, `PARTIAL`, `READY_FOR_ENTITY_RESOLUTION`, `CANCEL_REQUESTED` |
| `current_phase` | nullable; F009 phases |
| `optimistic_version` | integer ≥ 0; tăng mỗi transition |
| `dataset_disposition` | nullable `PASS` / `PASS_WITH_WARNINGS` / `FAIL` |
| `error_code` | redacted; F008 + catalog F009 |

Happy path: `QUEUED → RUNNING → READY_FOR_ENTITY_RESOLUTION`.

Cấm: `SUCCEEDED` toàn run (không thêm vào enum).

Drop check `status <> 'RUNNING'` từ F008.

## 5. StepRun extension

Unique `(tenant_id, run_id, step_key)` — **không** insert step structured thứ hai.

| Field | Rule |
| --- | --- |
| `status` | `QUEUED`, `PREFLIGHT`, `RUNNING`, `CHECKPOINTED`, `RETRYING`, `SUCCEEDED`, `SUCCEEDED_WITH_WARNINGS`, `PARTIAL`, `BLOCKED`, `FAILED`, `CANCELLED` (+ giữ `PLANNED` F008) |
| `phase` | `PREFLIGHT` … `COMPLETE` |
| `attempt_count` | ≥ 0 |
| `started_at` / `finished_at` | UTC nullable |

Terminal step không quay `RUNNING` bằng UPDATE trực tiếp.

## 6. StepAttempt

Mỗi lần thực thi. `attempt_id`, `tenant_id`, `step_id`, `attempt_number`, status,
error_code, `correlation_id`, timestamps. Một attempt active mỗi step.

## 7. AccessAttempt

Audit preflight/connect/query: binding_id, outcome, duration, `error_code`, không
password, không SQL values, không row payload.

## 8. BatchCheckpoint

Một hàng hiệu lực mỗi `(tenant_id, run_id, step_id)` hoặc history + current pointer —
`/implement` chọn một hàng current + immutable history MAY. Logical current:

- last committed `batch_sequence`
- cursor value (opaque string / bigint cho gold `id`)
- artifact references/checksums
- accumulated record/byte counts
- `source_snapshot_marker`
- `profile_version`
- `updated_at`

Mismatch profile/snapshot → `L2_CHECKPOINT_INVALID`.

## 9. ExtractedBatchManifest

Per batch: id, sequence, cursor start/end, counts, checksum, profile version,
snapshot marker, status, retryability, `artifact_id`, timestamps.

## 10. ArtifactManifest

`artifact_id`, kind (`EXTRACTED_BATCH` | `NORMALIZED_DATASET` | `QUARANTINE` |
`QUALITY_REPORT` | `STRUCTURED_MANIFEST`), uri, sha256, size, content_type,
record_count nullable, schema/ruleset/policy versions, state
(`WRITTEN`/`COMMITTED`/`ORPHAN`/`DELETED`), provenance summary **không** PII.

## 11. QualityReport (DB summary)

`report_id`, run/step, policy version, dataset disposition, accepted/warning/
quarantined/duplicate counts, issue counts by `rule_id` (JSONB **counts only**),
`artifact_id` đầy đủ trên object store. Không raw customer rows.

## 12. Layer2OutboxCommand extension

Giữ unique `(tenant_id, run_id, command_type)`. Additive: `attempt_count`,
`last_error_code`, `available_at`, `updated_at`. States F008:
`PENDING`/`CLAIMED`/`SENT`/`FAILED`/`DEAD_LETTER`.

Payload vẫn reference-only.

## 13. OutboxEvent (mới)

Completed event rows. Unique `(tenant_id, event_id)`. Type
`layer2.structured_processing.completed`, schema `1.0`, payload references only,
`correlation_id`, state `PENDING` P1.

## 14. NormalizedCustomerRecord / FieldProvenance / QualityIssue

Sống trên **object store** (NDJSON/JSON), không bảng hàng-per-record. Schema:
[contracts](./contracts/README.md).

Value states: `PRESENT`, `SOURCE_NULL`, `SOURCE_MISSING`, `INVALID`, `REDACTED`,
`NOT_APPLICABLE`.

Record disposition: `ACCEPTED`, `ACCEPTED_WITH_WARNINGS`, `QUARANTINED`,
`REJECTED_DUPLICATE`.

## 15. State transitions (F009 execution)

```text
Run:  QUEUED → RUNNING → READY_FOR_ENTITY_RESOLUTION
         ↘ RETRYING ↗
         → BLOCKED | FAILED | PARTIAL
         → CANCEL_REQUESTED → CANCELLED

Step: QUEUED → PREFLIGHT → RUNNING → CHECKPOINTED → (loop batches)
      → SUCCEEDED | SUCCEEDED_WITH_WARNINGS
      → BLOCKED | FAILED | PARTIAL | RETRYING | CANCELLED
```

## 16. Validation rules

- Tenant trên mọi FK/unique.
- Checksum `^[a-f0-9]{64}$`.
- Forbidden keys recursive trên row operational (password, token, …) giống F008.
- `raw_reference` chỉ trên snapshot F008; F009 không copy vào task/API.
