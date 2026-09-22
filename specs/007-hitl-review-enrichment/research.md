# Research — F006 HITL Review & Metadata Enrichment

Mọi mục Technical Context đã khóa. Không còn `NEEDS CLARIFICATION`.

Thư mục spec là `007-hitl-review-enrichment`; **Feature ID vẫn F006** (L1-M08). F007
Catalog Publication không nằm trong plan này.

## 1. HTTP surface: `/api/v6` bên cạnh v5 đóng

**Decision**: Review HTTP dùng schema `6.0` tại `/api/v6`. `/api/v1`–`/api/v5` và task
v1/v2/v3 không đổi. AnnotationProposal schema `5.0` là **input đóng**; F006 không thêm
trường review vào đó.

**Rationale**: v5 đã khóa classify. Pattern F004→F005 (v4 đóng → v5) lặp lại. Nhét review
vào v5 phá freeze F005.

**Alternatives considered**: Mở rộng `/api/v5` (nhanh nhưng phá tuyên bố F005). UI-only
không có contract (không testable, không handoff F007).

## 2. Command đồng bộ, không OperationRun mới cho decide

**Decision**: Claim, reassign, decide, đọc queue/package là **HTTP command ngắn** với
optimistic concurrency (`If-Match` = task version) và `Idempotency-Key` trên decide.
Không thêm `OperationType` hay task v4 cho P1.

Tạo ReviewTask từ classification xong: use case `IngestClassificationForReview` gọi **cùng
process** qua port `ReviewIntake` ở cuối `execute_classification` khi run terminal có
proposal. Không Celery riêng cho intake. Replay/fixture dùng
`POST /api/v6/classification-runs/{run_id}/review-tasks` idempotent.

**Rationale**: Constitution XI cấm long work trong POST (discovery/classify/index). Decide
là giao dịch ngắn + khóa phiên bản, đúng HITL. Engine OperationRun mới cho review sẽ phá
shared cancel/timeout mà spec không cần.

**Alternatives considered**: `review_decide` Celery task (thừa, tăng race). Polling proposal
table (trễ, dễ duplicate nếu không idempotent).

## 3. Identity: seed reviewer directory, không IAM mới

**Decision**: Giữ LocalBearer + `X-Tenant-ID` / `X-Environment-ID`. Thêm `X-Actor-ID`
(scoped id) đối chiếu **ReviewerDirectory** seed
(`infra/fixtures/review/reviewers-f006-v1.json`): role, domain assignments, evidence
scopes. `AccessContext.actor_id` hiện có đã là scoped id — map header vào đó cho v6;
v1–v5 giữ `local-developer` nếu không gửi actor (không đổi hành vi cũ).

Roles P1: `DATA_STEWARD`, `DOMAIN_REVIEWER`, `SECURITY_REVIEWER`, `PLATFORM_ADMIN`.
Mặc định demo: `steward-hr` (HR), `steward-crm`, `steward-gov` (default governance queue),
`steward-b` (reviewer thứ hai cho concurrency).

**Rationale**: Spec P1 cần hai reviewer thật cho claim/decide race. Full IdP/RBAC engine là
harden program đã defer. Seed file khớp glossary snapshot F005.

**Alternatives considered**: Một actor `local-developer` (không test được concurrent
eligibility). OIDC (ngoài slice).

## 4. Verified annotation: M08 sở hữu bảng thật

**Decision**: F005 `list_verified_annotations` đang trả `()`. F006 tạo aggregate
`VerifiedAnnotation` trong `layer1_catalog`, version hóa, liên kết decision. Port catalog
F005 đọc **cùng bảng** (không copy model). F005 vẫn không ghi `VERIFIED`.

**Rationale**: Fixture C và CR-05 cần verified hiện có. Stub rỗng không đủ HITL. Ownership
ghi thuộc M08; M07 chỉ đọc.

**Alternatives considered**: Bảng song song “review copy” (drift). Sửa proposal thành
verified (cấm spec).

## 5. Outbox trong cùng transaction, không broker mới

**Decision**: Bảng outbox Layer 1 (`review_outbox`) ghi `review.created`,
`review.claimed`/`review.reassigned`, `review.context_requested`, `review.decided`, và
`PublishEligibilityCommand` **cùng transaction** với decision/task. P1 publisher:
đánh dấu `published` in-process sau commit (hoặc để `pending` cho F007 đọc). Không Kafka,
không Slack. Không phát `layer1.asset.published`.

**Rationale**: Constitution XI SHOULD transactional outbox. Spec CR-09: decision không
unaudited. Infra queue hiện chỉ OperationTask.

**Alternatives considered**: Chỉ emit log (mất exactly-once-effective). Celery event payload
lớn (vi phạm reference-only).

## 6. ReviewPolicy file, maker-checker count=1 mặc định

**Decision**: `review-policy-f006-v1` JSON version hóa. P1: standard required_approval_count
= 1; first-time verification = true; Restricted **không** bắt buộc hai reviewer trên demo
nhưng field `required_approval_count` và `ReviewVote` 1-1 với decision được lưu. SLA due =
created + 48h ghi trên task; **không** worker overdue P1. Overdue **cấm** auto-approve trong
domain (invariant), dù status SLA chưa tick.

**Rationale**: Spec: contract quorum không được phá; enforcement hai người là P2. SLA engine
defer; no-auto-approve là P1.

**Alternatives considered**: Bắt maker-checker Restricted ngay (chậm demo). Bỏ vote entity
(phải migrate khi bật quorum).

## 7. Evidence ACL: reuse F004 access-filter

**Decision**: Decision package đọc EvidenceReference/ContextPackage qua port hiện có. Excerpt
đi qua cùng access-filter F004. Không quyền → `access_filtered=true`, không excerpt. Không
ACL engine mới, không live propagation.

**Rationale**: Spec US3; F004 đã có filter. Harden ACL defer.

## 8. Stale check: fingerprint so khớp, không generic “any schema change”

**Decision**: Khi GET package và khi decide, so `asset_version`, proposal/input fingerprint,
evidence/document versions trên claim, glossary/policy versions gắn task. Impact: field của
claim đổi hoặc evidence superseded. Unrelated schema field không stale mọi annotation.
F005 reclassify fingerprint mới → task cũ `STALE` nếu còn active.

**Rationale**: FR-STALE-004. Đơn giản hơn event impact graph đầy đủ.

## 9. REQUEST_MORE_CONTEXT: event only

**Decision**: Action ghi task `MORE_CONTEXT` + outbox `review.context_requested` (claim IDs,
gap, reason). F006 **không** gọi retrieve/classify. Fixture/test assert zero F004/F005 use
case invocation từ decide path. Re-review: ingest proposal mới → task mới +
`ReverificationLink`.

**Rationale**: Boundary F004/F005/F006. Tự retrieve sẽ phá slice.

## 10. Libraries và môi trường

**Decision**: 0 runtime library mới. FastAPI/Pydantic/SQLAlchemy/Alembic hiện có. Không UI
framework. Không OpenMetadata SDK. Shared timeout/cancel không đụng. Migration
`f006_0006_hitl_review` revises `f005_0005`.

**Rationale**: Constitution XV + delivery focus spec.

**Alternatives considered**: Review UI React (ngoài spec). Temporal workflow (thừa).
