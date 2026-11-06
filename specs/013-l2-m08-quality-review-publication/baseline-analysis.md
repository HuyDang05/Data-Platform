# Baseline analysis — L2-M08 Quality Validation & Review Workflow

**Observed at**: 2026-11-06  
**Checked-out commit**: `4c5a66bc0a59fcf9e54faf3f2a8ed9906358da4b` (`main`)  
**D2 declared baseline**: `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`

Repository có uncommitted work của L2-M07 tại thời điểm khảo sát. Phân tích này chỉ đọc và không
reset/checkout/ghi đè các thay đổi đó. `CHANGED_SINCE_BASELINE` là delta quan sát so với commit D2,
không đồng nghĩa đã nghiệm thu.

## Inventory

| Capability | Status | Verification | Evidence path / symbol | Observation |
| --- | --- | --- | --- | --- |
| M08 package boundary | SKELETON | VERIFIED_WITH_EVIDENCE | `src/data_platform/layer2/quality_review/README.md` | README nói foundation-only; domain/application/ports/infrastructure hầu như `__init__` |
| Owner-neutral review contracts | IMPLEMENTED / CHANGED_SINCE_BASELINE | UNVERIFIED_FOR_M08 | `quality_review/public/v1/review.py`: `ReviewRequirementV1`, `ReviewOutcomeV1`, `AppliedReviewReceiptV1` | Strict DTO cơ bản có exact target/run binding; chưa đủ D2 task/lease/decision/effect semantics |
| Review intake/task/lease repository | MISSING | UNVERIFIED | không có application/domain implementation tương ứng | Chưa có durable intake độc lập final node hoặc task state/CAS |
| Quality rule registry/evaluator | MISSING | UNVERIFIED | không có `QualityRuleV1`, `QualityReportV1` hay evaluator | Chưa có QR-001..016/QUALITY-1 |
| Critic boundary | MISSING | UNVERIFIED | không có M08 critic adapter/use case | Không được suy từ M06 model runtime |
| Owner effect dispatch/reconcile | MISSING | UNVERIFIED | owners có một số `apply_review` commands; M08 dispatcher/receipt reconciler vắng | Public bridge cần hoàn thiện, không được gọi private commands |
| Artifact V2 stage/verify/commit | IMPLEMENTED | VERIFIED_WITH_EVIDENCE / NOT_FINAL | `publication/application/service.py`: `DurableArtifactService`; `contracts/v2` | Encrypted intermediate artifact catalog tồn tại; `completed_modules` capability gate không chứng minh final quality |
| V2 acknowledgement | IMPLEMENTED | VERIFIED_WITH_EVIDENCE / NOT_FINAL | `DurableArtifactService.acknowledge`, `PublicationAcknowledgementV2` | Consumer acknowledgement không là durable per-entry final receipt |
| Final publication V3 | MISSING | UNVERIFIED | không có `contracts/v3/publication.py` hoặc `layer3_publication_v3.py` | Bắt buộc required delta, không đổi tên V2 |
| Manifest/head/receipt lifecycle | MISSING | UNVERIFIED | không có M08 manifest aggregate/repository | V2 per-artifact lifecycle không đáp ứng desired set/head CAS/partial/revoke |
| M01 final completion/wait set | PARTIAL / CHANGED_SINCE_BASELINE | UNVERIFIED_FOR_M08 | `processing_workflow/public/v2`, domain snapshots/steps | Có V2 generation/reference work; typed M08 wait-set/reevaluation/final receipt validation chưa hiện hữu đầy đủ |
| M05/M06/M07 owner outcomes | PARTIAL / CHANGED_SINCE_BASELINE | UNVERIFIED_FOR_FULL_BRIDGE | owner review ports/commands; contract tests for M08 compatibility | Producer-side pieces có nhưng chưa chứng minh lost-receipt query, typed M05 correction, closure reevaluation |
| Layer 5 management projection | PARTIAL / CHANGED_SINCE_BASELINE | UNVERIFIED_FOR_M08 | `layer5/management_gateway/api.py`, `layer2_runtime.py`, `layer2_capabilities.py` | Existing facade/status chưa đủ management v2 quality/task/effect/manifest semantics |
| M08 persistence/migration/tests | MISSING | UNVERIFIED | không có `m08_` migration hoặc M08 test suites | Không có acceptance/performance/security/recovery evidence |

## What exists versus target

Code hiện tại đã tiến xa hơn baseline D2 ở M01 V2 references và review contracts dùng chung, đồng
thời M06/M07 đã bổ sung producer-side review compatibility. Tuy nhiên M08 vẫn là skeleton. Shared
publication V2 có giá trị làm intermediate/development foundation nhưng không đáp ứng final
publication V3: không có desired manifest batch, exact receipt equality, stable publication key,
manifest head CAS, environment-kind evidence hay lifecycle authority của M08.

Không capability nào ở trên cho phép đổi checkpoint CP-L2-04. Fake/local M06/M07 hoặc package import
không chứng minh quality workflow, durable review effect hay final publication.

## Documentation drift

- Constitution còn câu lịch sử “Layer 2 has not been implemented in the active runtime”. Code hiện
  đã có implementation M01–M07 ở nhiều mức độ. Đây là status drift; các governance principles về
  module ownership, contract-first, dependency direction và evidence vẫn có hiệu lực.
- `quality_review/README.md` mô tả foundation-only và phù hợp với trạng thái M08 hiện tại.
- `specs/README.md` trước lượt này mới liệt kê đến M07; cần thêm canonical mapping M08.
- Registry/checkpoint hiện có uncommitted M07 edits. Lượt SPECIFY không thay checkpoint status và
  không tự promote contract.

## Dependency / contract delta register

| Owner | Consumer | Current contract/state | Required delta | Compatibility impact | Blocking gate |
| --- | --- | --- | --- | --- | --- |
| M08 | M01/L5 | no quality public report | `QualityRule/Result/ReportV1`, exact readers/events | additive v1 | quality/status integration |
| M05/M06/M07 | M08 | compact `ReviewRequirementV1` | issue-set, scope/evidence/due/action/input binding semantics; version if wire breaks | preserve existing V1 or major/additive version | early intake/dedupe |
| M08 | owners | compact `ReviewOutcomeV1` | server-attested actor, expected owner revision/generation/cancel fence/typed patch | version if breaking | safe owner apply |
| M05/M06/M07 | M08 | `AppliedReviewReceiptV1` basics | exact successor/rejection/input/result checksum + query by outcome ID | additive/versioned | effect/wait-set resolution |
| M01 | M08 | processing V2 refs/steps | typed wait-set classes, reevaluation-ready, rework lineage counter, final completion verification | capability-gated V2 delta | no-deadlock/final completion |
| Shared publication | M08 | V2 per-artifact stage/commit + acknowledgement | V3 final commit request, per-entry/batch durable receipts, environment kind, resolve/lifecycle | V2 retained unchanged; new V3 | final PUBLISHED |
| M08 | M01/L3/L5 | no authoritative manifest registry | `ArtifactManifestV1`, head/read/lifecycle/events/completion | additive | visibility/completion/revoke |
| L5 gateway | UI | management v1/intermediate projection | `/api/management/v2/layer2` task/effect/quality/manifest/capability projections | v1 retained/labelled intermediate | acceptance UI/API |
| Auth boundary | M08/L5 | dev/test headers may exist | trusted principal/org/role/scope binding | environment gate | authorization |
| Retention owner/shared infra | M08 | per-artifact TTL candidates | public reference graph/pins, dry-run/audit, tombstone lifecycle | additive | safe cleanup |

Tất cả delta trên là `DRAFT/PROPOSED/REQUIRED_DELTA`; không contract nào được gọi `PUBLISHED` hoặc
implemented chỉ vì xuất hiện trong specification.

## Resolved tensions

| Statements | Resolution captured in spec |
| --- | --- |
| D1 BR05 dùng thang 0.95/0.80; D2 dùng basis points | D2 chi tiết hóa: `<8000`, `8000..9499`, `>=9500`; giữ nghĩa D1 |
| D1 critic tối đa 3 iteration; D2 giới hạn calls/generations | 3 calls/generation, 6 shared calls/journey, 2 content rework generations |
| D1 output gọi `ArtifactManifestV1`; D2 nói final publication V3 | Manifest domain contract vẫn V1; transport/final receipt boundary là V3 |
| Existing V2 acknowledgement trông như publication evidence | Chỉ intermediate/consumer ack; không thay V3 durable receipts |
| Wait-set-resolved thường mới resume nhưng evaluator phải tự đóng quality blocker | Typed `reevaluation-ready` là ngoại lệ duy nhất để chạy closure/evaluator, không cấp publish |
| Review override trong D1 | Chỉ `AUTHORIZED_REVIEW`; `NEVER` integrity/ACL/evidence không override kể cả admin |

Không còn xung đột semantics bắt buộc phải hỏi lại. Runtime configuration thiếu được xử lý fail
closed và không chặn viết PLAN.

## Baseline conclusion

- M08 business implementation: **SKELETON/MISSING**, không nghiệm thu.
- Reusable foundations: owner-neutral review DTO và encrypted publication V2, nhưng đều cần public
  contract deltas/bridges; không được giả là final M08 capability.
- Verification state: **UNVERIFIED** cho BR/AC/NFR M08; no test/checkpoint evidence được tạo trong
  SPECIFY.
