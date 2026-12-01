<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Luồng khóa luận dùng bộ 18 luật và manifest riêng thay vì công bố qua V3 push.
> - Review chỉ APPROVE/REJECT; EDIT/REWORK, revoke, retention chưa làm.
> - Cổng publication V3 và API management v2 đã gỡ.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research decisions — L2-M08 Quality Validation & Review Workflow

Các quyết định dưới đây tổng hợp D1/D2, spec 013, baseline code và Phase 0 research. Không còn
planning clarification chưa giải quyết; identities/profiles/retention/model credentials là operator
configuration fail-closed.

## R-01 — Review intake tách khỏi final evaluator

**Decision**: `ReviewIntake` là application service/worker route độc lập, transactionally ghi inbox,
requirement/task, wait-set delta và outbox dù `VALIDATE_QUALITY` chưa runnable. Wait set tách
`human_blockers`, `owner_effect_blockers`, `quality_blockers`; typed `reevaluation-ready` chỉ mở đúng
closure để evaluator chạy, còn `wait-set-resolved` chỉ phát sau khi quality blockers đóng.

**Rationale**: Tránh M05 `WAITING_REVIEW` chặn M06/M07/final node trong khi chưa có task.

**Alternatives considered**: tạo task trong final node (deadlock); resume ngay sau accepted decision
(effect chưa applied); boolean `needs_review` (mất exact scope/version/effect).

## R-02 — Quality aggregate thuần, xác định và bất biến

**Decision**: Tách immutable `RuleBundle`, `QualityRule`, `EvaluationSession`, `RuleResult`, completed
`QualityReport` và append-only `RuleAdjudication`. `QUALITY-1` là pure domain function với explicit
configuration/technical failures và ordered gate. `QR-016` chỉ chạy receipt phase.

**Rationale**: Cho phép chứng minh T08-01/02/03/19/20 không cần DB/provider, giữ machine result khi
human adjudicate và ngăn denominator manipulation.

**Alternatives considered**: tính score trực tiếp từ DB; bỏ rejected/error khỏi denominator; critic
finding tự tạo FAIL — đều bị loại vì khó tái lập hoặc trao sai authority.

## R-03 — Task, decision và owner effect là ba authority khác nhau

**Decision**: `ReviewTask` giữ state/version/exact target; lease dùng DB clock/CAS. `ReviewDecision`
là immutable server-attested request. `OutcomeEffect` giữ `PENDING/APPLIED/FAILED`. Submit transaction
lookup duplicate sau auth nhưng trước stale, rồi atomically insert decision, terminal task, pending
effect và outbox; trả 202 với decision/effect refs.

**Rationale**: Async owner application không thể được biểu diễn đúng bằng terminal task duy nhất.

**Alternatives considered**: task terminal=applied; browser actor headers; stale-before-duplicate.

## R-04 — Version review bridge thay vì sửa V1

**Decision**: Giữ strict `ReviewRequirementV1`, `ReviewOutcomeV1` (`ACCEPT`) và
`AppliedReviewReceiptV1` cho compatibility. Tạo owner-neutral V2 chứa issue/dependency/due/action,
expected owner revision, generation/cancellation fence, actor attestation và exact successor/
rejection binding. Human `ReviewDecisionV1.APPROVE` được mapper thành owner action; không đổi literal
V1. V1 adapter chỉ dùng khi capability/contract test chứng minh binding tương đương.

**Rationale**: V1 đã có consumers/unknown-field rejection; D2 delta là breaking semantics.

**Alternatives considered**: thêm required fields/đổi enum V1; opaque refs; private owner command.

## R-05 — Owner apply và lost-receipt recovery

**Decision**: Owner port có `dispatch_outcome` và `get_applied_receipt(org,outcome_id)`. Owner dedupe
theo outcome ID, tự validate/bất biến successor. M08 chỉ mark applied khi receipt exact binding khớp;
stale/invalid/rework receipt không resolve wait set.

**Rationale**: Không distributed transaction; query-by-outcome khôi phục receipt mất mà không apply
lần hai.

**Alternatives considered**: outcome ID mới; M08 ghi owner tables; giả applied khi receipt mất.

## R-06 — Rework authority thuộc root lineage/M01

**Decision**: M08 phát typed rework request, M01 atomic cấp generation/counter. Counter theo root
target lineage, tối đa 2; EDIT content và REWORK tiêu thụ cycle, plain APPROVE không. Đổi policy/model/
context tạo replay run.

**Rationale**: Task-local counter bị bypass bằng replacement ID; M01 đã sở hữu generation/fence.

**Alternatives considered**: counter trong task/M08; critic tự loop; retry đổi snapshot.

## R-07 — V2 intermediate và V3 final publication

**Decision**: Giữ `contracts/v2` và `DurableArtifactService` cho per-artifact intermediate staging.
Tạo `contracts/v3/publication.py`, M08 publication port và shared durable adapter. V3 có prepare/status/
paged receipts/resolve/lifecycle; `PublicationAcknowledgementV2` không thể validate như receipt V3.

**Rationale**: V2 capability readiness không bind exact desired set/run/generation/durable payload.

**Alternatives considered**: mở rộng/đổi tên V2; capability flag=PUBLISHED; private V3 inside M08.

## R-08 — M08 sở hữu manifest, shared package chỉ là bridge

**Decision**: `ArtifactManifest`, head, intent, verified receipts và lifecycle nằm trong M08. Shared
publication chỉ verify/store qua V3, không quyết định quality/partial/supersession/visibility.

**Rationale**: Giữ đúng tám modules và một mutable authority.

**Alternatives considered**: đặt business lifecycle trong shared service; Layer 3 tự chọn entries.

## R-09 — Deterministic desired manifest và exact receipts

**Decision**: Scope `(org,root_run_id,output_collection_id)`; key `H(org,scope,version,checksum)`;
canonical sort/root. Receipt validation kiểm exact set/count/root, no missing/extra/duplicate, org/key/
manifest/artifact/version/plaintext checksum/size/access/profile và `DURABLE`. >500 entries dùng pages
bound root/count. Production-like bridge decrypts/rehashes plaintext.

**Rationale**: Cho phép same-key recovery và ngăn cross-tenant/extra-object/checksum drift.

**Alternatives considered**: org/source scope; new key on timeout; listing as desired set; HEAD-only.

## R-10 — Recoverable publication transaction

**Decision**: persist DRAFT intent → COMMITTING/key → external V3 outside transaction → exact receipt
verification → one DB transaction rechecks generation/head/cancel, persists receipts, CASes head,
publishes/supersedes and writes audit/outbox/completion. Retry same key; integrity mismatch quarantine;
crash after DB commit replays existing outbox.

**Rationale**: Atomic visibility without pretending SQL/object-store/Layer3 distributed transaction.

**Alternatives considered**: network call under DB lock; expose durable staging; broker exactly-once.

## R-11 — Partial, correction, revoke và retention

**Decision**: partial off by default and composed before V3; only frozen optional items with closure.
Correction publishes new version/receipts then CAS+supersedes predecessor in same transaction. Revoke
writes deny overlay before propagation and never auto-falls back. Retention uses approved class plus
reference pins/reachability/dry-run/audit; legal erase is tombstone/redaction lifecycle.

**Rationale**: Receipt set remains complete for desired view, no lost head/security gap/evidence loss.

**Alternatives considered**: partial as missing receipt; supersede first; last-write-wins; fixed TTL;
wait for consumer ack before deny.

## R-12 — Management/API/event compatibility

**Decision**: Add management `/api/management/v2/layer2`, retain v1 as `INTERMEDIATE_ONLY`. Trusted
auth binds principal/org/roles. Mutations require idempotency+expected version; 202=accepted only.
Events are ≤64KiB reference-only, aggregate-versioned, at-least-once with inbox and separate logical
effect uniqueness. M01 consumes reevaluation/wait/rework/completion; owners consume outcome; L3/L5
consume manifest lifecycle.

**Rationale**: Không phá existing clients và không dùng broker/browser làm authority.

**Alternatives considered**: modify v1; body/vector/evidence in events; broker ordering/exactly-once;
generic completed-modules flag.

## R-13 — Persistence, testing and evidence

**Decision**: Add one `l2m08_0001` revision to current Layer 2 lineage, `m08_*` only; register M08
metadata in layer2 env. Transaction boundaries match intake/decision/receipt/evaluation/publication.
Use DB clock/frozen clock, real PostgreSQL for concurrency/failpoints, encrypted object store for
production-like receipt verification, deterministic fakes only for unit/application gates.

**Rationale**: Satisfies ownership, RPO=0, CAS and evidence separation.

**Alternatives considered**: Redis/Celery authority; in-memory concurrency evidence; separate Alembic
base; fake receipt as production proof.
