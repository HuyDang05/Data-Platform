# Data Model — F000 Foundation

**Owner**: `data_platform.foundation`

**Operational database/schema**: dedicated operational PostgreSQL / `platform_core`

**Migration namespace**: `public.alembic_version_foundation`, head `f000_0001`

**Out of scope**: mọi Source, Asset, Metadata, Evidence, Classification, Review và
ProcessingPlan entity của Layer 1.

F000 có hai persistent entity nhỏ để làm smoke workflow và audit có thể kiểm chứng. Các model
cấu hình/build/health là runtime value object; CRM chỉ là một tài nguyên tách biệt và không có
ORM model hay migration trong repository này.

## 1. EnvironmentConfiguration (runtime value object)

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `profile` | enum | `development`, `test`, `ci`; explicit, không default production |
| `environment_id` | string 3–64 | `[a-z0-9][a-z0-9-]*`; test/CI phải chứa run suffix |
| `tenant_id` | string 3–64 | local synthetic context; không phải tenant doanh nghiệp |
| `compose_project` | string 3–63 | dev cố định; test/CI unique theo run |
| `bind_host` | IP | F000 chỉ cho `127.0.0.1` hoặc container-internal address |
| `api_port` | uint16 | port host kiểm tra trước start; không tự kill owner |
| `operational_identity` | DatabaseIdentity | canonical host, port, database name |
| `crm_identity` | DatabaseIdentity | phải khác operational identity |
| `operational_password_file` | path | file tồn tại, nằm trong secret root, không log content |
| `crm_password_file` | path | tương tự, file riêng |
| `dev_token_file` | path | file secret riêng; không có token inline setting |
| `health_check_timeout_seconds` | finite positive | default 2, max theo overall health budget |
| `health_overall_timeout_seconds` | finite positive | default 5 |
| `publish_timeout_seconds` | finite positive | default 5 |
| `smoke_deadline_seconds` | finite positive | default 60 |
| `worker_soft_limit_seconds` | finite positive | default 5 |
| `worker_hard_limit_seconds` | finite positive | default 10; soft < hard < deadline |
| `max_execution_attempts` | integer | default 3; 1–5 |
| `result_retention_hours` | finite positive | default/minimum guarantee 24 |

### Configuration invariants

1. Operational và CRM identity so sánh sau canonicalization, không theo tên biến.
2. `test`/`ci` không được dùng compose project, environment, database name hoặc secret
   directory thuộc development.
3. Mọi budget hữu hạn, dương và thỏa quan hệ soft < hard < visibility < deadline.
4. Secret chỉ được đọc từ file runtime; value bị wrap bằng secret type và không serialize.
5. Validation hoàn tất trước migration, queue publish hoặc database mutation.

## 2. ApplicationBuild (runtime immutable value object)

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `application_name` | string | constant `data-platform` |
| `application_version` | SemVer | F000 bắt đầu `0.1.0` |
| `source_revision` | git SHA | 40 lowercase hex; build arg, không lấy từ mutable working tree runtime |
| `built_at` | UTC datetime | build metadata |
| `supported_migration_heads` | set[string] | exact Alembic head, F000: `f000_0001` |

`application_version` khác `schema_version` contract và migration revision. Health/log
dùng cùng một ApplicationBuild instance từ composition root.

## 3. DatabaseIdentity (runtime value object)

| Field | Type | Validation / meaning |
| --- | --- | --- |
| `host` | normalized hostname | lowercase, trim trailing dot |
| `port` | uint16 | PostgreSQL port |
| `database` | normalized identifier | lowercase; không chấp nhận empty |

User/password/options không thuộc identity comparison và không được render trong error.
Trong Compose, operational và CRM đã có hostname khác nhau nên identity chắc chắn tách.

## 4. SmokeRun (persistent aggregate)

**Table**: `platform_core.smoke_runs`

**Owner/write path**: foundation smoke repository; API use case tạo/đọc, worker use case claim/
complete. Không layer nào được ghi trực tiếp.

| Field | PostgreSQL type | Null | Rule |
| --- | --- | --- | --- |
| `id` | uuid PK | no | logical task ID, server-generated |
| `schema_version` | varchar(8) | no | exact `1.0` |
| `producer` | varchar(64) | no | `data-platform-api` |
| `environment_id` | varchar(64) | no | access/idempotency scope |
| `tenant_id` | varchar(64) | no | access/idempotency scope |
| `actor_id` | varchar(64) | no | resolved from dev token |
| `idempotency_key` | varchar(128) | no | safe opaque charset; không phải secret |
| `request_fingerprint` | char(64) | no | SHA-256 canonical request body |
| `request_payload` | jsonb | no | validated synthetic `probe/nonce` only |
| `correlation_id` | uuid | no | request → publish → worker → result/log |
| `state` | varchar(16) | no | enum below |
| `dispatch_state` | varchar(16) | no | `pending/published/unconfirmed` |
| `dispatch_attempt_count` | integer | no | starts 0, monotonic ≥0 |
| `execution_attempt_count` | integer | no | starts 0, monotonic, max configured |
| `execution_token` | uuid | yes | Celery task ID; bằng logical run `id`, stable across retry |
| `deadline_at` | timestamptz | no | DB UTC created time + 60 seconds |
| `result_payload` | jsonb | yes | only present on succeeded |
| `error_code` | varchar(64) | yes | normalized, sanitized |
| `error_message` | varchar(256) | yes | safe public message, no raw exception |
| `retryable` | boolean | yes | only when error exists |
| `build_version` | varchar(32) | no | application build that accepted run |
| `source_revision` | char(40) | no | build provenance |
| `created_at` | timestamptz | no | DB UTC default |
| `updated_at` | timestamptz | no | monotonic per successful transition |
| `started_at` | timestamptz | yes | first successful claim |
| `completed_at` | timestamptz | yes | terminal transition time |
| `retained_until` | timestamptz | no | at least completed/created +24h |
| `row_version` | bigint | no | starts 1; CAS increments |

### Indexes and constraints

- Primary key: `id`.
- Unique: `(environment_id, tenant_id, actor_id, idempotency_key)`.
- Index: `(environment_id, tenant_id, id, state)` for authorized status lookup.
- Index: `(state, deadline_at)` for bounded reconciliation.
- Check: counters nonnegative, `row_version > 0`, `deadline_at > created_at`.
- Check: `result_payload IS NOT NULL` only for `succeeded`; succeeded has no error.
- Check: `failed/timed_out` require error code/message/retryable and `completed_at`.
- Check: `queued/running` have no result and no `completed_at`.
- Check: running has execution token, attempt ≥1 and `started_at`.
- Request payload is validated before persistence and never contains arbitrary text, PII or token.

### Idempotency algorithm

1. Authenticate and validate environment/tenant.
2. Validate schema `1.0`; canonicalize request JSON; compute SHA-256.
3. Insert `queued/pending` with unique scoped key in a transaction.
4. On unique conflict, select with the same full scope:
   - same fingerprint → return/recover the existing logical run;
   - different fingerprint → `IDEMPOTENCY_KEY_REUSED` (409), no mutation.
5. A run outside actor/tenant/environment scope is indistinguishable from absent (404).

The uniqueness remains valid beyond the minimum 24-hour availability. `retained_until` được
đặt lại thành ít nhất `completed_at + 24h` khi terminal. F000 không tự động xóa row; một
feature retention sau có thể thêm audited cleanup/migration.

## 5. SmokeRun state machine

```text
QUEUED ──valid atomic claim──> RUNNING ──valid result/CAS──> SUCCEEDED
   │                            │
   │                            ├──permanent/retry exhausted──> FAILED
   │                            │
   └──deadline materialized─────┴────────────────────────────> TIMED_OUT
```

| Current | Trigger | Guard | Next | Effect |
| --- | --- | --- | --- | --- |
| — | valid first submit | scoped key absent | queued | persist intent, deadline, fingerprint |
| queued | publish ack | before deadline | queued | dispatch → published |
| queued | publish ambiguous/fail | operation budget exhausted | queued | dispatch → unconfirmed |
| queued | valid worker delivery | token/context/checksum valid, before deadline | running | token set, attempt=1, started |
| running | same-token retry/redelivery | attempt < max, before deadline | running | attempt++, clear transient error |
| running | valid deterministic result | token/version match | succeeded | result + completed, terminal |
| running | permanent/retry exhausted | token/version match | failed | safe error + completed, terminal |
| queued/running | GET/startup reconciliation | DB time ≥ deadline | timed_out | safe reason + completed, terminal |
| terminal | any late callback/delivery | always | unchanged | acknowledge/no-op, audit duplicate |

Invalid transitions are rejected/no-op with structured reason. A worker may only change a row
whose environment, tenant, checksum, execution token and row version match. API never marks
success from broker ack.

## 6. Dispatch state

Dispatch state is orthogonal to execution state:

- `pending`: durable row exists, publish chưa được xác nhận.
- `published`: producer nhận broker acknowledgement.
- `unconfirmed`: publish failed or acknowledgement ambiguous within bounded operation.

`published` does not mean worker ran. Re-publish of queued pending/unconfirmed is allowed
under an explicit same-key submit before deadline. Each submit operation has at most three
publish attempts and five seconds; lifetime dispatch count remains observable.

## 7. Smoke payload and deterministic result

Validated request payload:

```json
{
  "probe": "ping",
  "nonce": "2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1"
}
```

Canonical JSON uses UTF-8, sorted keys and no insignificant whitespace. Result:

```json
{
  "probe": "pong",
  "input_sha256": "<64 lowercase hex>"
}
```

This proves request→DB→broker→worker→DB→API without accepting free-form business data.

## 8. AuditEvent (persistent append-only record)

**Table**: `platform_core.audit_events`

**Owner**: foundation audit repository.

| Field | PostgreSQL type | Null | Rule |
| --- | --- | --- | --- |
| `id` | uuid PK | no | server-generated |
| `schema_version` | varchar(8) | no | `1.0` |
| `actor_id` | varchar(64) | no | resolved actor or `anonymous` for allowed diagnostic |
| `action` | varchar(64) | no | allowlisted verb, e.g. `smoke.submit` |
| `target_type` | varchar(32) | no | e.g. `smoke_run` |
| `target_id` | uuid | yes | absent if rejected before target exists |
| `environment_id` | varchar(64) | no | access context |
| `tenant_id` | varchar(64) | yes | null only for anonymous health |
| `correlation_id` | uuid | no | matches response/log |
| `result` | varchar(16) | no | `allowed`, `denied`, `failed` |
| `error_code` | varchar(64) | yes | normalized, no raw detail |
| `occurred_at` | timestamptz | no | DB UTC |
| `build_version` | varchar(32) | no | provenance |

No update/delete repository method exists in F000. Audit has no payload, header, token,
password, DSN, raw exception or error stack.

## 9. HealthObservation (ephemeral response model)

| Field | Type | Rule |
| --- | --- | --- |
| `schema_version` | string | `1.0` |
| `producer` | string | `data-platform-api` |
| `status` | enum | healthy/degraded/unhealthy |
| `application` | ApplicationBuild subset | name/version/source revision |
| `observed_at` | UTC datetime | one observation |
| `correlation_id` | uuid | response header and body agree |
| `checks` | fixed object | operational_db, migration, broker |
| `scope` | fixed object | worker=false, crm=false with explanatory labels |

Dependency detail is an allowlisted status/error code/duration only. It excludes endpoint,
database name, user, DSN, stack or raw exception.

## 10. ErrorEnvelope (ephemeral/public model)

| Field | Type | Rule |
| --- | --- | --- |
| `schema_version` | string | `1.0` |
| `producer` | string | component name |
| `code` | stable enum/string | machine-actionable |
| `message` | string | safe human message |
| `retryable` | boolean | false for validation/auth/config/permission |
| `timestamp` | UTC datetime | generated at boundary |
| `correlation_id` | uuid | always present |
| `details` | allowlisted object/null | field, dependency, run ID/status URL, revisions only |

Exceptions are mapped inside adapters/API boundary. Domain/application uses typed base errors,
not FastAPI response types.

## 11. Migration ownership and permissions

- Application operational credential can read/write `platform_core.smoke_runs` and insert/
  read `audit_events`; no CRM access.
- Migration credential targets only operational DB and owns `platform_core`; it is not
  passed to worker tasks/messages.
- CRM credential belongs only to CRM service/provisioning. F000 application does not test it
  as a source credential.
- Redis has no host port and carries only the versioned queue message in
  [contracts/smoke-task.schema.json](./contracts/smoke-task.schema.json). API đặt Celery
  transport task ID bằng `task_id`, nên retry/redelivery/same-key publish giữ cùng token.

Database-role hardening beyond these separate credentials is deferred, but no component gets
one DSN that can target both databases.
