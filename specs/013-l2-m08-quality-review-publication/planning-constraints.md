# Planning constraints — L2-M08 Quality Validation & Review Workflow

File này ghi lại các quyết định kỹ thuật đã được D2 khóa để PLAN không tự chọn lại. Nó không phải
implementation plan, migration/schema executable hay task list.

## Classification

- `EXISTING`: đã quan sát trong code, không đồng nghĩa final acceptance.
- `REQUIRED_DELTA`: phải thiết kế/triển khai và version hóa ở PLAN/IMPLEMENT.
- `OPERATOR_CONFIGURATION`: giá trị/version/identity phải được cung cấp; thiếu thì fail closed.
- `DEFERRED`: ngoài MVP hoặc cần owner/evidence gate riêng.

## Package and ownership anchors

| Decision | Classification | Source |
| --- | --- | --- |
| M08 package `src/data_platform/layer2/quality_review/` theo domain/application/ports/infrastructure/public | EXISTING skeleton / REQUIRED_DELTA behavior | D2 §6.11, §10 |
| Shared artifact storage ở `layer2/publication`; M08 sở hữu manifest/final decision, không tạo module thứ 9 | EXISTING / REQUIRED_DELTA | D2 §6.8–6.11 |
| M08 DB prefix `m08_` | REQUIRED_DELTA | D2 §6.11 |
| API mới dưới `/api/management/v2/layer2`; V1 giữ `INTERMEDIATE_ONLY` | REQUIRED_DELTA | D2 §7.1–7.3 |
| Domain/application không import framework/ORM/network/model SDK/private owner packages | REQUIRED_DELTA gate | Constitution III, D2 §6.11 |

## Contract shapes and canonicalization

- `QualityRuleV1`: exact ID/version/checksum, target kinds, applicability ref, dimension, severity
  `INFO/WARNING/ERROR/CRITICAL`, blocking, waiver `NEVER/AUTHORIZED_REVIEW`, implementation ref/hash,
  input/evidence roles, weight và remediation. Implementation ref là allowlisted key, không eval code.
- `QualityRuleResultV1`: exact target/rule, status `PASS/WARN/FAIL/NOT_APPLICABLE/ERROR`, protected
  observed/expected refs, evidence/reasons/score/duration/time. `ERROR` không đổi thành NA.
- `QualityReportV1`: evaluation/generation/target set/bundle/formula refs, per-dimension scores,
  machine/adjudicated scores, confidence summary, blockers/review/critic refs, gate decision và
  `EVALUATING/COMPLETE/TECHNICAL_ERROR`. Gate chỉ đọc `COMPLETE`.
- Canonical hashes/roots dùng SHA-256 trên canonical serialized shape đã version hóa. Exact algorithm
  chi tiết phải được contract examples khóa trong PLAN; không dùng timestamp trong semantic identity.
- Large collections dùng paginated set refs/root/count; V3 receipt pagination bắt buộc khi >500
  entries. Status/event payload tối đa 64 KiB và reference-only.

Classification: review DTO cơ bản là `EXISTING`; quality/report/manifest/V3 shapes là
`REQUIRED_DELTA`. Contract break phải major/new version; không sửa V1/V2 tại chỗ.

## QUALITY-1 locked rules

- Dimension weights: completeness 15; validity/schema 15; consistency/referential 15; uniqueness 5;
  timeliness 5; evidence/support 25; lineage 10; policy/confidence 10.
- Dimension score = floor(weighted applicable rule scores / applicable rule weights). Binary values:
  PASS 10000, WARN 5000, FAIL 0. Ratio = floor(10000×valid/expected).
- NA loại tử/mẫu khi có applicability proof; empty applicable bundle = `CONFIGURATION_ERROR`;
  `ERROR`/unknown denominator = `TECHNICAL_ERROR`.
- Group score dùng dimension weights; final content score là MIN mọi included group. Evidence,
  lineage, policy compliance luôn applicable với artifact sẽ publish.
- Gate order: technical error; unwaivable blocking fail; score<8000; pending mandatory review hoặc
  8000..9499; cuối cùng >=9500 + accepted producers + no pending effect mới PASS.
- `QR-001..QR-015` thuộc content/effect evaluation; `QR-016` thuộc receipt-validation phase và không
  làm sai weighted content score trước commit.

Classification: `REQUIRED_DELTA`, D2 §6.2–6.3.

## Critic budgets and boundaries

- `MULTI_AGENT_BOUNDED`: deterministic rules trước; tối đa 3 critic calls/generation, 6 shared
  generator+critic calls/target journey, tối đa 2 content rework generations.
- Critic request chỉ có authorized minimal refs, allowlisted rules/profile/template, remaining budget
  và generation. Finding chỉ dùng five D2 kinds và `REVIEW/REWORK` suggestion.
- Unknown tenant/target/rule/evidence/checksum bị discard; supported-but-unconfirmed finding chỉ tạo
  proposal. Không persist chain-of-thought hoặc dùng self-score.
- Rule-only/single-agent flow không phải gọi critic nếu workflow không yêu cầu.

Classification: behavior `REQUIRED_DELTA`; exact model/profile/template/credentials và budget roots
là `OPERATOR_CONFIGURATION`, thiếu thì critic route fail closed/human review.

## Review, lease and owner-effect constraints

- Requirement ID: `H(org, producer, target_version, issue_set_hash, policy_root)`; redelivery không
  reset due date. Task UUID/version/state bind exact target/generation/evidence/actions/role.
- Lease TTL 15 phút, due_at mặc định 72 giờ; DB server clock, CAS, renew ≤15 phút và không vượt due.
- Decision note ≤2000 chars; patch ≤32 KiB và ≤20 operations; only `test/add/replace/remove` trên
  explicit allowlist, không `move/copy`.
- Idempotency `(org,decision_id)` và HTTP key. Sau auth, lookup duplicate trước stale/lease checks.
  Same canonical hash returns old result; different hash → `L2-IDEMPOTENCY-CONFLICT`.
- Decision/outbox transaction → owner public apply → receipt/query-by-outcome → dependent closure →
  reevaluation. Không distributed transaction hoặc owner table write từ M08.
- Max content rework cycles=2 trên root target lineage; EDIT content consumes cycle, plain APPROVE
  does not. Policy/model/context change creates replay run.

Classification: `REQUIRED_DELTA`, D2 §6.5–6.7.

## Persistence constraints

Planned owner entities: `evaluation_sessions`, `rule_bundles`, `rule_results`, `quality_reports`,
`review_requirements`, `review_tasks`, `review_leases`, `review_decisions`, `rule_adjudications`,
`outcome_effects`, `wait_sets`, `publication_intents`, `manifests`, `manifest_heads`,
`artifact_receipts`, `lifecycle_commands`, `audit_log`, `inbox`, `outbox`, all under `m08_`.

Required semantic uniqueness:

- `(org,requirement_id)`, `(org,decision_id)`, `(org,task_id,accepted_target_version)`,
  `(org,outcome_id)`, `(org,scope_key,manifest_version)`, `(org,publication_key)`, `(org,event_id)`.
- Manifest head authority `(org,scope_key)` with expected revision CAS.
- Task/current head mutable by CAS; decisions/results/payload manifests immutable. Tenant key is
  present in references; no cascade delete immutable decision/evidence when UI task is removed.

Concrete SQL types/index names/migration order belong PLAN. Classification: `REQUIRED_DELTA`, D2
§6.11.

## Manifest and publication V3

- `manifest_scope_key=(organization,root_run_id,output_collection_id)`. Correction/replay across run
  only supersedes via explicit `replaces_manifest_ref`; never scope by org/source alone.
- `publication_key=H(org,manifest_scope_key,manifest_version,desired_manifest_checksum)`.
- Groups: `RAW/CURATED/ENTITIES/SEMANTIC/CHUNKS/EMBEDDINGS`; required/applicable comes from frozen
  workflow registry, never downgraded because execution failed.
- V2 stage/commit remains intermediate (`EXISTING`). Add `contracts/v3/publication.py` and
  `ports/layer3_publication_v3.py` (`REQUIRED_DELTA`); do not rename `PublicationAcknowledgementV2`.
- V3 methods: `prepare_commit`, `get_commit_status`, paged `read_receipts`, `apply_lifecycle`,
  `resolve_manifest_binding`. Receipt requires `DURABLE`, exact org/key/manifest/artifact version,
  plaintext checksum, size, durable ref, retention, adapter and environment kind
  `DEVELOPMENT/PRODUCTION_LIKE/LAYER3`.
- Development/fake receipt must not be reported as Layer 3 production evidence. Production-like
  bridge verifies decrypted plaintext checksum, not only object metadata.

Classification: V2 `EXISTING`; all final V3/batch/head/lifecycle behavior `REQUIRED_DELTA`; real
Layer 3 service `DEFERRED` with separate evidence gate. Source: D2 §6.8–6.10.

## Publication transaction and recovery

1. Persist immutable DRAFT intent/desired manifest and check generation/head/access.
2. External storage calls occur outside SQL transaction; transition to COMMITTING with stable key.
3. Verify exact receipt set equality. Missing waits/reconciles; integrity mismatch quarantines and
   `FAILED_COMMIT`; transient timeout queries same key.
4. One DB transaction rechecks generation/head/cancel fence, stores receipts/publication, CASes head,
   writes audit/outbox/completion and supersedes predecessor only after successor is publishable.
5. Reader exposes only authoritative PUBLISHED binding; consumer materialization/index readiness is
   separate.

Retry maximum 3 attempts/cycle; reconcile every 30 seconds, ≤20 intents/batch; active publication
deadline 15 minutes then `PAUSED_DEPENDENCY` with same-key recovery action. These values are
`REQUIRED_DELTA` from D2 §6.9, not tuning suggestions.

## Partial, revoke and retention

- `allow_partial_publication=false` default. Only explicit optional group/item may be omitted;
  omissions bind exact targets/reasons/results/counts/checksums/downstream impact and closure.
- Baseline may omit whole optional `EMBEDDINGS`; item partial requires explicit snapshot policy.
- Revoke requires role, reason, incident, expected head/version and idempotency; authoritative deny
  overlay precedes async consumer acknowledgement. No automatic fallback to predecessor.
- Retention class comes from approved profile (`OPERATOR_CONFIGURATION`). Active run/review,
  published manifest/citation, audit/legal hold pin references. Cleanup is dry-run/audited and may
  delete only unreferenced eligible staging/orphans. Legal erase uses tombstone/redaction lifecycle.

## API and event constraints

- GET cursor page default 50/max 200, stable `(created_at,id)` and cursor bound to tenant/filter/
  snapshot. Evidence preview max 4000 Unicode code points with separate authorization.
- Mutation POST requires `Idempotency-Key` 1..128 and expected version/If-Match. Strict unknown field
  422; async owner/rework/publication 202; conflict 409; unconfigured dependency 503 non-retryable
  with action; 429 for rate limit.
- Problem Details includes safe type/title/status/detail/instance/code/retryable/incident/field errors
  and authorized current version; never raw stack/payload.
- Events use `EventEnvelopeV1`, aggregate version and exact refs. Inbox dedupes event IDs; logical
  effect uniqueness remains separate. New event names listed in D2 §7.4 must remain versioned.

Classification: `REQUIRED_DELTA`; trusted identity/role assignment is `OPERATOR_CONFIGURATION` owned
outside M08.

## Verification environments and deferred boundaries

Evidence must identify exact commit, config, fixtures and environment:

- Development adapter: contract/application feedback only.
- Production-like PostgreSQL + encrypted object store: durable bridge, crash/failpoint, receipt and
  recovery acceptance.
- Future Layer 3 service: separate end-to-end receipt/serving evidence; not implied by prior two.

Synthetic fixtures use org-test-A/B, frozen clock and canonical builders; no long sleeps, fake hashes
or claims about connected business data. Full OCR, PostgreSQL source reader, native Docs, vector
index/search/RAG, real Layer 3, load/chaos/SLO and Layer 4 Recall@k remain `DEFERRED`.

## PLAN handoff gates

PLAN must preserve contract-first → domain → application/ports → infrastructure/API → tests/evidence
sequence, must not promote CP-L2-04, and must not infer that V2 stage/commit or local fake tests satisfy
final publication. Missing operator config is represented as a fail-closed readiness reason, not a
reason to select a provider/model/threshold silently.
