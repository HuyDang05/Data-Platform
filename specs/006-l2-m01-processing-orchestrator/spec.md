# Module Specification: L2-M01 — Processing Workflow Orchestrator

**Tên tiếng Việt**: Module điều phối quy trình xử lý  
**Status**: DRAFT  
**Owner**: Layer 2 / L2-M01  
**Boundary**: Workflow intake, durable orchestration state and processing control  
**Date**: 2026-10-26

## Purpose and outcomes

L2-M01 tiếp nhận duy nhất contract công bố manifest chính thức từ Layer 1, chọn một workflow xử
lý phù hợp và điều phối công việc qua các module L2-M02…L2-M08. Module bảo đảm mỗi publication
ngữ nghĩa tạo tối đa một processing run, workflow đã chọn không thay đổi trong suốt run, công việc
có thể phục hồi sau lỗi và mọi control action đều có kết quả xác định, có audit.

L2-M01 sở hữu quyết định *khi nào* một bước đủ điều kiện chạy và *bước nào* theo sau. Module không
sở hữu cách đọc hoặc biến đổi dữ liệu nghiệp vụ và không diễn giải kết quả chuyên môn thay cho
module thực thi.

## User scenarios and testing

### US-01 — Tiếp nhận publication an toàn (Priority P1)

Một platform operator công bố một manifest hợp lệ ở Layer 1. L2-M01 tiếp nhận event, kiểm tra toàn
bộ binding và tạo đúng một `ProcessingRun` cùng workflow snapshot bất biến.

**Acceptance scenarios**

1. **Given** cùng một publication hợp lệ được giao lại nhiều lần với cùng hoặc khác delivery,
   **when** intake hoàn tất, **then** chỉ một run gốc tồn tại và mọi delivery đều trỏ tới run đó.
2. **Given** event có major version không hỗ trợ, binding sai, reference hết hạn/bị revoke hoặc asset
   thiếu/không eligible, **when** intake diễn ra, **then** event bị fail closed và được quarantine
   với reason code an toàn; không có step command nào được phát.
3. **Given** event hợp lệ chứa nhiều asset, **when** run được tạo, **then** mỗi asset có route xác
   định, có dependency và vẫn nằm trong cùng organization/source/config/manifest snapshot.

### US-02 — Điều phối đúng DAG cho MongoDB và Drive (Priority P1)

Platform operator theo dõi một run mà không cần biết provider implementation. MongoDB documents
đi qua M02 rồi M04; Drive PDF/DOCX/TXT đi qua M03 rồi M04; các nhánh downstream và M08 tuân theo
policy đã được snapshot.

**Acceptance scenarios**

1. **Given** asset `MONGODB_DOCUMENTS`, **when** workflow được chọn, **then** DAG có M02 → M04 và
   không có M03 cho asset đó.
2. **Given** Drive asset có MIME PDF, DOCX hoặc TXT, **when** workflow được chọn, **then** DAG có
   M03 → M04 và không có M02 cho asset đó.
3. **Given** M04 hoàn tất, **when** artifact status được nhận, **then** chỉ các nhánh M05/M06/M07
   được cho phép bởi artifact metadata và policy snapshot mới được activate; M08 chỉ được activate
   sau mọi nhánh đã activate đạt terminal-success.
4. **Given** default policy thay đổi sau khi run bắt đầu, **when** run tiếp tục hoặc resume, **then**
   DAG, rule, deadline và budget của run không thay đổi.

### US-03 — Phục hồi, pause, resume và cancel (Priority P1)

Operator có thể kiểm soát một workflow dài hạn mà không tạo step hoặc effect trùng khi worker lỗi,
lease hết hạn hoặc acknowledgement bị mất.

**Acceptance scenarios**

1. **Given** worker crash sau external I/O nhưng trước acknowledgement, **when** command được giao
   lại, **then** cùng semantic effect key được dùng và prior receipt/status được tái sử dụng.
2. **Given** lease hết hạn, **when** recovery đánh giá step, **then** stale worker bị fencing và step
   tiếp tục từ checkpoint gần nhất theo retry budget.
3. **Given** run ở `PAUSED`, **when** resume hợp lệ, **then** run tiếp tục cùng snapshot và không
   chạy lại step đã thành công.
4. **Given** cancel đã được chấp nhận, **when** scheduler đánh giá DAG, **then** không step mới nào
   được activate hoặc dispatch.

### US-04 — Replay có kiểm soát (Priority P2)

Operator replay một run terminal để khôi phục orchestration mà không nhân đôi business effect.

**Acceptance scenarios**

1. **Given** run terminal, **when** replay được chấp nhận, **then** một run identity mới được tạo với
   `replay_of_run_id` và `root_run_id` liên kết run gốc.
2. **Given** replay giữ nguyên publication và snapshot, **when** step tương ứng được đánh giá,
   **then** semantic effect key cũ được tái sử dụng và effect đã có receipt không được tạo lại.
3. **Given** yêu cầu đổi input hoặc policy, **when** được gửi dưới dạng replay, **then** yêu cầu bị
   từ chối vì đó là một reprocessing request mới ngoài phạm vi replay.

## Scope

### In scope

- Intake canonical `layer1.source-manifest.published.v1` bằng `EventEnvelopeV1` và versioned
  `ManifestPublishedPayloadV1`.
- Schema/version validation, organization isolation và fail-closed manifest/reference/asset binding.
- Durable inbox, transport dedupe, semantic dedupe và liên kết mọi delivery với kết quả intake.
- Ownership của `ProcessingRun`, `StepRun`, `WorkflowSnapshot`, checkpoint reference,
  orchestration decision, command delivery intent và effect receipt linkage.
- Deterministic workflow selection, dependency activation, dispatch eligibility và terminal outcome.
- Pause, resume, cancel, replay, deadline/budget enforcement, lease recovery và stale-worker fencing.
- Versioned step command/status contracts và read-only run/step projections.
- Audit-safe errors, correlation/causation, provenance và checkpoint evidence cho CP-L2-01/02.

### Out of scope

- Import, query, join hoặc ghi Layer 1 domain, repository, ORM, management projection hay bảng dữ liệu.
- Đọc MongoDB document hoặc Google Drive bytes; gọi `PublishedAssetReaderV1` hay provider SDK.
- Parse PDF/DOCX/TXT, OCR, ingest record, normalize/clean data hoặc xây business artifact.
- Entity resolution, record linkage, semantic/relation extraction, gọi LLM, chunking hoặc embedding.
- Tự tính quality, tự approve/reject review, hoặc tự quyết định publication; M08 sở hữu gate này.
- Thuật toán và persistence thuộc M02–M08; catalog/search/vector schema dài hạn của Layer 3.
- API/UI quản trị, deployment, Docker/Kubernetes, load/chaos test và production hardening đầy đủ.
- Reprocessing với input hoặc policy mới; thao tác này cần contract/use case riêng trong tương lai.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `EventEnvelopeV1<ManifestPublishedPayloadV1>` / `layer1.source-manifest.published.v1` | L1-M03 | L2-M01 | v1 baseline | M01 chỉ dùng `data_platform.layer1.contracts.v1`; unsupported major bị quarantine |
| `ManifestIntakeReceiptV1` | L2-M01 | L1 delivery/operations consumers | DRAFT v1 | same delivery or semantic publication returns the prior linked outcome |
| `ProcessingStepCommandV1` | L2-M01 | L2-M02…L2-M08 | DRAFT v1 | additive minor only; breaking fields require new major |
| `ProcessingStepStatusV1` | L2-M02…L2-M08 | L2-M01 | DRAFT v1 | consumer tolerates registered additive minor; breaking state semantics require new major |
| `WorkflowControlCommandV1` | Authorized control surface | L2-M01 | DRAFT v1 | command identity and expected revision are mandatory in v1 |
| `ProcessingRunStatusV1` | L2-M01 | Operations/L5 and checkpoint consumers | DRAFT v1 | immutable historical fields; additive projections only |

`ProcessingStepCommandV1` MUST contain command/contract version, step identity, target module,
operation, workflow context, organization/source/config/manifest/reference/asset bindings when
needed, immutable input artifact references, checkpoint reference, policy/snapshot identity,
deadline/budget, attempt, fencing token, idempotency/effect key, correlation and causation. Nó MUST
NOT chứa raw document, file bytes, extracted text, normalized records, embedding, raw secret hoặc
credential material. Read reference chỉ được chuyển cho M02/M03 khi bước đó cần đọc published asset.

`ProcessingStepStatusV1` MUST contain command/step/run identity, accepted fencing token, state,
attempt, safe reason code, retryability, checkpoint reference, immutable output artifact/evidence
references, effect receipt identity, timestamps, correlation and causation. Nó MUST NOT mang
business payload hoặc secret. Status có binding sai, token cũ hoặc organization khác bị fail closed.

## Domain invariants

- **L2-M01-BR01**: Input duy nhất từ Layer 1 MUST là canonical event
  `layer1.source-manifest.published.v1` trong `EventEnvelopeV1`; management handoff projection và
  mọi event Layer 1 khác không phải intake contract của M01.
- **L2-M01-BR02**: M01 MUST validate registered envelope/event/payload versions trước khi ghi nhận
  acceptance. Unknown major MUST bị quarantine; minor chỉ được chấp nhận khi registry tuyên bố
  backward compatible.
- **L2-M01-BR03**: Envelope, manifest, reference và mọi published asset MUST khớp tuyệt đối
  `organization_id`, `source_id`, `config_version_id`, `manifest_id`, `manifest_version` và
  `adapter_pin`; `aggregate_id/version` MUST khớp manifest identity/version.
- **L2-M01-BR04**: Reference MUST có status `ACTIVE`, chưa hết hạn tại thời điểm acceptance và có
  capability `READ_PUBLISHED_ASSET`; M01 không query Layer 1 để bổ sung hoặc sửa reference.
- **L2-M01-BR05**: Payload MUST có ít nhất một published asset, mọi asset MUST là `ELIGIBLE`, có
  stable identity và binding đúng. Asset thiếu, ineligible hoặc trùng identity với nội dung binding
  khác MUST bị quarantine.
- **L2-M01-BR06**: M01 MUST hỗ trợ `MONGODB_DOCUMENTS` và Drive `FILE_BYTES` với MIME PDF, DOCX,
  TXT. Contract/data kind/MIME khác MUST fail closed với reason code ổn định.
- **L2-M01-BR07**: Semantic intake key MUST được xác định từ contract major, organization, source,
  config version, manifest identity và manifest version; `event_id` không thuộc semantic key.
- **L2-M01-BR08**: Mỗi semantic intake key MUST ánh xạ tới tối đa một original `ProcessingRun`.
  Redelivery theo cùng `event_id` hoặc publication tương đương chỉ tạo delivery receipt mới hoặc
  trả receipt cũ, không tạo run mới.
- **L2-M01-BR09**: Workflow snapshot MUST được tạo trước khi run chuyển sang `RUNNING` và MUST bất
  biến sau đó. Snapshot gồm contract/policy versions, asset routes, toàn bộ node/edge cho phép,
  conditional activation rules, deadline, retry/budget và quality-gate dependency.
- **L2-M01-BR10**: MongoDB asset MUST route M02 → M04; Drive PDF/DOCX/TXT MUST route M03 → M04.
- **L2-M01-BR11**: Snapshot MUST khai báo các nhánh điều kiện M05/M06/M07 sau M04. Runtime chỉ
  activate subset theo artifact metadata và rule đã snapshot; activation không được sửa snapshot.
- **L2-M01-BR12**: M08 MUST phụ thuộc mọi terminal-success branch đã activate. Chỉ status contract
  của M08 mới quyết định quality/review/publication outcome; M01 chỉ áp dụng outcome đó vào run.
- **L2-M01-BR13**: M01 MUST NOT đọc hoặc suy luận business payload. Orchestration decision chỉ dựa
  trên versioned metadata, artifact/reference identity, status, policy snapshot và checkpoint.
- **L2-M01-BR14**: Mỗi run và step MUST có monotonic revision. Control command/status update có
  expected revision sai MUST không thay đổi state và MUST trả conflict an toàn.
- **L2-M01-BR15**: Mỗi leased attempt MUST có monotonic fencing token. Status/heartbeat từ token cũ
  MUST không thể commit checkpoint, artifact reference, effect receipt hoặc state transition.
- **L2-M01-BR16**: Command redelivery của cùng step attempt MUST giữ nguyên command identity và
  semantic effect key. Attempt mới MAY có command identity mới nhưng MUST giữ effect key khi
  intended business effect không đổi.
- **L2-M01-BR17**: Lost acknowledgement hoặc worker crash sau external I/O MUST được phục hồi bằng
  effect receipt/idempotent status; M01 MUST NOT yêu cầu tạo lại effect đã được xác nhận.
- **L2-M01-BR18**: Pause MUST chặn activation/dispatch mới và cho phép in-flight work dừng ở safe
  checkpoint. Resume MUST dùng cùng snapshot và không chạy lại terminal-success step.
- **L2-M01-BR19**: Sau khi cancel được chấp nhận, M01 MUST không activate/dispatch step mới. Cancel
  không rollback effect đã commit; run chỉ thành `CANCELLED` khi mọi in-flight step đã terminal hoặc
  được fencing an toàn.
- **L2-M01-BR20**: Replay chỉ áp dụng cho run terminal, MUST tạo run identity mới, giữ
  `replay_of_run_id`/`root_run_id`, copy nguyên snapshot và tái sử dụng semantic effect key. Replay
  không được mutate run gốc.
- **L2-M01-BR21**: Deadline hoặc retry/budget exhaustion MUST chặn dispatch mới và tạo terminal
  outcome ổn định; không được retry vô hạn hoặc âm thầm tăng budget.
- **L2-M01-BR22**: Reference revoked/expired được báo trước dispatch hoặc qua downstream status MUST
  chặn step đọc mới và quarantine affected run. M01 không tự đổi reference hoặc bypass fail-closed.
- **L2-M01-BR23**: Redelivery của cùng `WorkflowControlCommandV1.command_id` MUST trả cùng outcome
  mà không lặp state transition. Cùng command identity với action, run hoặc expected revision khác
  MUST bị quarantine như idempotency conflict.

## Workflow and state model

### Run states

| State | Meaning | Allowed next states |
| --- | --- | --- |
| `PLANNED` | Intake hợp lệ, snapshot đã sealed | `RUNNING`, `CANCEL_REQUESTED`, `QUARANTINED` |
| `RUNNING` | Có thể activate/dispatch step | `PAUSE_REQUESTED`, `CANCEL_REQUESTED`, `SUCCEEDED`, `FAILED`, `QUARANTINED` |
| `PAUSE_REQUESTED` | Chặn work mới, chờ safe checkpoints | `PAUSED`, `CANCEL_REQUESTED`, `FAILED`, `QUARANTINED` |
| `PAUSED` | Không có work mới, snapshot giữ nguyên | `RUNNING`, `CANCEL_REQUESTED`, `FAILED`, `QUARANTINED` |
| `CANCEL_REQUESTED` | Chặn work mới, thu hồi/fence in-flight work | `CANCELLED`, `FAILED`, `QUARANTINED` |
| `SUCCEEDED` | M08 gate thành công | terminal |
| `FAILED` | Non-retryable failure hoặc deadline/budget exhausted | terminal |
| `CANCELLED` | Cancel hoàn tất an toàn | terminal |
| `QUARANTINED` | Unsafe/unsupported/binding/reference ambiguity cần review | terminal |

Terminal run không được transition. Resume chỉ từ `PAUSED`; replay tạo run khác thay vì mở terminal
run. Một run không thể `SUCCEEDED` nếu còn activated step chưa terminal-success hoặc M08 chưa trả
quality/review/publication success.

### Step states

| State | Meaning | Allowed next states |
| --- | --- | --- |
| `PENDING` | Dependency chưa đạt | `READY`, `SKIPPED`, `CANCELLED` |
| `READY` | Đủ dependency và budget | `DISPATCHED`, `CANCELLED`, `QUARANTINED` |
| `DISPATCHED` | Durable command intent đã phát, lease/fence đã cấp | `RUNNING`, `RETRY_WAIT`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `QUARANTINED` |
| `RUNNING` | Worker giữ lease hợp lệ | `RETRY_WAIT`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `QUARANTINED` |
| `RETRY_WAIT` | Retryable failure/lease expiry trong budget | `READY`, `CANCELLED`, `FAILED`, `QUARANTINED` |
| `SUCCEEDED` | Receipt/checkpoint/artifact refs đã commit | terminal |
| `SKIPPED` | Conditional rule snapshot không activate node | terminal |
| `FAILED` | Non-retryable hoặc budget/deadline exhausted | terminal |
| `CANCELLED` | Step bị chặn/fenced bởi cancel | terminal |
| `QUARANTINED` | Binding, reference, effect hoặc status không an toàn | terminal |

Duplicate hoặc out-of-order status MUST là no-op có audit nếu đã được supersede. Lease expiry cho
phép recovery chuyển work chưa terminal sang `RETRY_WAIT`; attempt tiếp theo cấp fencing token lớn
hơn, giữ checkpoint và semantic effect key.

## Use cases and ports

### Use cases

- Consume manifest publication; validate and record deterministic intake outcome.
- Select and seal a workflow snapshot for all eligible assets.
- Evaluate dependencies and dispatch eligible step commands.
- Accept versioned step statuses, checkpoints, artifacts and effect receipts.
- Request/effect pause, resume and cancel with revision checks.
- Recover expired leases and resume from safe checkpoints.
- Replay a terminal run with linked identity and unchanged snapshot/effect semantics.
- Read run/step history and current state without mutating workflow.

### Required ports

- Durable inbox/dedupe port with event and semantic uniqueness.
- Processing run, step, snapshot, decision and checkpoint persistence ports owned by M01.
- Durable step-command publication and step-status consumption ports.
- Workflow-policy resolver that returns a versioned policy before snapshot sealing.
- Clock/deadline and lease coordination ports.
- Audit/evidence port containing safe metadata only.
- Read-only run/step projection port for authorized operations consumers.

M01 has no port for provider content, Layer 1 tables, parsing, model inference, embedding or quality
calculation.

## Data ownership

- **InboxRecord**: delivery identity, event identity, semantic intake key, validation outcome,
  reason, timestamps and linked original run.
- **ProcessingRun**: run/root/replay identity, semantic intake key, organization binding, state,
  revision, snapshot identity, deadline/budget and terminal outcome.
- **StepRun**: module/operation, dependency state, attempt, lease/fencing token, effect key,
  checkpoint/artifact/evidence references, safe error and revision.
- **WorkflowSnapshot**: immutable contract/policy versions, asset routes, nodes, edges, conditional
  rules, budgets and M08 gate dependencies.
- **Checkpoint**: opaque, versioned resume reference and owning step/module; never raw payload.
- **OrchestrationDecision**: deterministic decision type, inputs by identity/version, outcome,
  reason, correlation/causation and snapshot revision.
- **CommandDelivery/EffectLink**: durable dispatch identity and consumer effect receipt linkage used
  for redelivery/recovery.

Only L2-M01 may write this state in the independent `layer2_processing` migration namespace. Other
modules communicate through public contracts and MUST NOT query or write M01 tables. Retention
must preserve run lineage, snapshot and dedupe/effect evidence for at least the configured replay
and audit window; expiry MUST not permit an old event to silently create a duplicate run.

## Security and failure model

### Error policy

| Class | Examples | Required outcome |
| --- | --- | --- |
| Retryable | temporary downstream unavailable, bounded timeout, lease expiry | `RETRY_WAIT` with bounded backoff, same effect key and remaining budget |
| Non-retryable | deterministic module rejection, invalid control transition | step/run `FAILED`; no automatic retry |
| Quarantined | binding mismatch, unknown major, unsupported data kind/MIME, ambiguous effect/status | intake or run `QUARANTINED`; no step dispatch |
| Reference inactive | expired/revoked/missing capability before read, downstream `REFERENCE_REVOKED` | affected run `QUARANTINED`; no reference substitution |
| Deadline/budget exceeded | run deadline, max attempts or declared budget exhausted | deterministic `FAILED`; no new command |

- **L2-M01-NFR01**: Every read, write, command and status MUST be organization-bound; cross-
  organization identity reuse MUST fail closed without revealing the existence of another tenant.
- **L2-M01-NFR02**: Event, command, status, audit and error surfaces MUST exclude raw business
  payload, file bytes, extracted content and secrets; credential references remain opaque.
- **L2-M01-NFR03**: Accepted intake, snapshot, state transition, dispatch intent, checkpoint and
  effect linkage MUST survive process/worker restart without manual reconstruction.
- **L2-M01-NFR04**: Retry MUST be bounded by snapshot attempt/deadline/budget policy and preserve
  command/effect idempotency; unbounded retry is forbidden.
- **L2-M01-NFR05**: Concurrent control/status operations MUST use revision and fencing semantics so
  that exactly one valid transition wins and stale workers cannot commit.
- **L2-M01-NFR06**: Every state-changing decision MUST retain actor/module, reason code, timestamp,
  contract/snapshot version, correlation and causation sufficient for replay audit.
- **L2-M01-NFR07**: Under the agreed normal checkpoint workload, at least 99% of valid publication
  events MUST receive a durable intake outcome and run identity within 5 seconds, excluding time
  spent executing downstream business steps.
- **L2-M01-NFR08**: A recovery scan MUST make an expired lease eligible for deterministic recovery
  within one configured lease interval and MUST never accept a later stale-token completion.
- **L2-M01-NFR09**: Public contracts and state/reason enumerations MUST be machine-verifiable and
  contract-drift checked; a DRAFT contract cannot be used to claim checkpoint completion.

## Acceptance criteria

- **L2-M01-AC01**: Delivering the same valid event 100 times, including lost acknowledgements,
  produces exactly one original `ProcessingRun`, one sealed snapshot and 100 traceable delivery
  outcomes linked to that run.
- **L2-M01-AC02**: A fixture containing MongoDB assets produces only M02 → M04 intake paths before
  downstream conditional branches; no M03 command is emitted for those assets.
- **L2-M01-AC03**: Fixtures containing Drive PDF, DOCX and TXT produce only M03 → M04 intake paths;
  unsupported MIME is quarantined before dispatch.
- **L2-M01-AC04**: Changing the default policy after a run starts does not change snapshot checksum,
  nodes, edges, conditional rules, deadline or budget of that run.
- **L2-M01-AC05**: After a worker crash at every command/status acknowledgement boundary, recovery
  resumes from the last committed checkpoint with no duplicate effect receipt or completed step.
- **L2-M01-AC06**: Once cancel is accepted, repeated scheduling cycles emit zero new step commands;
  stale worker statuses cannot reopen work.
- **L2-M01-AC07**: Replay of a terminal run creates a distinct run identity linked to original/root
  run, copies the snapshot checksum and creates zero duplicate business effects.
- **L2-M01-AC08**: Invalid event/payload version, binding mismatch, inactive reference, missing or
  ineligible asset and unsupported data kind each produce a stable fail-closed outcome and no run
  step dispatch.
- **L2-M01-AC09**: Pause reaches `PAUSED` after in-flight work checkpoints; resume continues the
  same snapshot and does not redispatch terminal-success steps.
- **L2-M01-AC10**: Lease-expiry concurrency tests prove only the newest fencing token can commit
  status/checkpoint/artifact references.
- **L2-M01-AC11**: Contract and architecture evidence proves M01 imports only Layer 1 public v1
  contracts and performs zero provider-reader, provider-SDK or Layer 1 table access.
- **L2-M01-AC12**: Step command/status fixtures contain only approved identities, references,
  context and safe metadata; secret scanning and payload-shape tests find no raw document, bytes,
  extracted text, normalized record or credential material.
- **L2-M01-AC13**: M08 is never activated before all activated M05/M06/M07 branches succeed, and
  M01 never substitutes its own quality/publication decision for the M08 status.
- **L2-M01-AC14**: Retryable, non-retryable, quarantined, reference-revoked and deadline/budget
  failures each follow the specified state path with bounded commands and audit evidence.
- **L2-M01-AC15**: Gửi lại cùng pause, resume, cancel hoặc replay command 100 lần tạo đúng một
  accepted control effect; command identity bị tái sử dụng với nội dung khác tạo zero state change.

## Success criteria

- Mọi scenario AC01–AC15 đều có deterministic fixture và kết quả lặp lại được mà không cần truy cập
  provider content hay Layer 1 internal state.
- 100% publication bị từ chối hoặc quarantine tạo zero step command; 100% publication hợp lệ tạo
  đúng DAG tương ứng với từng asset và một sealed snapshot.
- Recovery matrix tại mọi command/status acknowledgement boundary tạo zero duplicate business
  effect và không mất terminal receipt/checkpoint.
- Concurrent-control và lease-expiry evidence chứng minh một valid transition winner, zero stale
  commit và zero step mới sau accepted cancel.
- Contract, architecture, organization-isolation, secret/payload-exclusion và checkpoint evidence
  đều pass mà không có skip, xfail hoặc placeholder được tính là hoàn thành.

## Dependencies and assumptions

- CP-L2-00 remains PASS for its explicitly local contract/fixture scope and supplies the canonical
  event, manifest, reference, asset and public read-boundary contracts. This spec does not promote
  CP-L2-00 or Layer 1 live acceptance.
- Layer 2 foundation supplies common context, immutable artifact/provenance references and the
  independent `layer2_processing` namespace; their presence does not implement M01.
- M02/M03 own actual asset reads and must enforce reference binding/expiry again at read time.
- M02–M08 consumers honor command identity, semantic effect key, fencing token and status contract.
  CP-L2-01 cannot pass until this producer/consumer compatibility is executable.
- Policy is resolved and versioned before snapshot sealing. A policy change affects only later
  original runs, not active/resumed/replayed runs.
- Reference revoke during execution is conveyed through a versioned downstream status; M01 does
  not subscribe to a second Layer 1 intake event or query Layer 1 state.
- A completed external effect has a durable, immutable receipt that can be returned on redelivery.

## Acceptance checkpoints

1. **CP-L2-00 — prerequisite only**: Canonical Layer 1 event/payload/reference and fixture parity
   remain drift-free. M01 MUST not add another Layer 1 representation or mark this gate again.
2. **CP-L2-01 — M01 with M02/M03 intake paths**: Inbox/semantic dedupe, state machines, sealed DAG,
   MongoDB/Drive routing, versioned command/status compatibility, crash recovery, control actions
   and no-payload architecture evidence pass. This is the first checkpoint that may claim M01
   orchestration behavior, and only with real consumer fixtures.
3. **CP-L2-02 — M04 normalized-output boundary**: M01 proves that M04 completion activates only
   branches allowed by the sealed snapshot, consumes artifact references without payload access,
   recovers checkpoints idempotently and gates M08 correctly. M04 correctness remains owned by
   L2-M04 and cannot be claimed by M01 evidence alone.

No checkpoint may be marked PASS from this DRAFT specification. Evidence must record exact commit,
environment, fixtures, commands, results and remaining external acceptance.

## Clarifications

No blocking clarification remains. Defaults and assumptions above must be revalidated during
planning; any change to replay semantics, supported data kind or module ownership requires an
explicit spec amendment before implementation.
