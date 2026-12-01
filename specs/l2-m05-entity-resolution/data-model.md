# Mô hình dữ liệu: L2-M05 — Entity Resolution & Record Linkage

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m05_entity_resolution`](../../src/data_platform/layer2_processing/m05_entity_resolution) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Metadata, index và review trong `layer2_processing.m05_*`; batch/snapshot ở object store.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m05_batch_pages` | 8 |  |
| `layer2_processing.m05_batches` | 8 |  |
| `layer2_processing.m05_block_entries` | 8 |  |
| `layer2_processing.m05_candidate_pair_heads` | 8 |  |
| `layer2_processing.m05_candidates` | 8 |  |
| `layer2_processing.m05_checkpoints` | 8 |  |
| `layer2_processing.m05_command_inbox` | 8 |  |
| `layer2_processing.m05_conflicts` | 8 |  |
| `layer2_processing.m05_decisions` | 8 |  |
| `layer2_processing.m05_effects` | 8 |  |
| `layer2_processing.m05_entity_heads` | 8 |  |
| `layer2_processing.m05_evaluations` | 8 |  |
| `layer2_processing.m05_features` | 8 |  |
| `layer2_processing.m05_gold_fixtures` | 8 |  |
| `layer2_processing.m05_member_entity_heads` | 8 |  |
| `layer2_processing.m05_member_logical_heads` | 8 |  |
| `layer2_processing.m05_member_profiles` | 8 |  |
| `layer2_processing.m05_member_successors` | 8 |  |
| `layer2_processing.m05_members` | 8 |  |
| `layer2_processing.m05_memberships` | 8 |  |
| `layer2_processing.m05_policy_assignments` | 8 |  |
| `layer2_processing.m05_policy_registry` | 8 |  |
| `layer2_processing.m05_relations` | 8 |  |
| `layer2_processing.m05_review_decisions` | 8 |  |
| `layer2_processing.m05_review_outbox` | 8 |  |
| `layer2_processing.m05_review_requirements` | 8 |  |
| `layer2_processing.m05_scope_declarations` | 8 |  |
| `layer2_processing.m05_segment_promotions` | 8 |  |
| `layer2_processing.m05_sessions` | 8 |  |
| `layer2_processing.m05_snapshots` | 8 |  |
| `layer2_processing.m05_status_outbox` | 8 |  |
| `layer2_processing.m05_transitions` | 8 |  |
| `layer2_processing.m05_work_manifests` | 8 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m05_batch_pages`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_batches`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_block_entries`** — **organization_id** (String), **block_digest** (String), **member_version_id** (String), block_code (String), block_version (String), evidence_root (String), state (String), created_at (DateTime)

**`layer2_processing.m05_candidate_pair_heads`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_candidates`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_checkpoints`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_command_inbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_conflicts`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_decisions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_effects`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_entity_heads`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_evaluations`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_features`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_gold_fixtures`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_member_entity_heads`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_member_logical_heads`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_member_profiles`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_member_successors`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_members`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_memberships`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_policy_assignments`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_policy_registry`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_relations`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_review_decisions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_review_outbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_review_requirements`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_scope_declarations`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_segment_promotions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_sessions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_snapshots`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_status_outbox`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_transitions`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

**`layer2_processing.m05_work_manifests`** — **organization_id** (String), **identity** (String), session_id (String), state (String), checksum (String), revision (BigInteger), created_at (DateTime), safe_payload (LargeBinary)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `ErrorCode` | `INVALID_BINDING`, `BOUNDED_WORK_EXCEEDED`, `STALE_REVIEW`, `FATAL_CONFLICT`, `STALE_REVISION`, `INVALID_TRANSITION`, `NOT_FOUND`, `DEADLINE_EXCEEDED` |
| `SessionState` | `CREATED`, `FROZEN`, `RUNNING`, `SEALED`, `FAILED` |
| `FeatureAvailability` | `OBSERVED`, `MISSING`, `UNKNOWN`, `INVALID`, `REDACTED`, `NOT_APPLICABLE` |
| `ResolutionCheckpointKind` | `WORK_MANIFEST`, `CANDIDATE`, `DECISION`, `TRANSITION`, `TERMINAL` |
| `CanonicalizationVersion` | `L2-M05-CANONICAL-JSON-V1` |
| `EntityType` | `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION` |
| `CandidateKind` | `SAME_ENTITY`, `TYPED_RELATION` |
| `DecisionZone` | `AUTO_LINK`, `NEEDS_REVIEW`, `NO_LINK` |
| `ConflictSeverity` | `NONE`, `REVIEWABLE`, `FATAL` |
| `RelationType` | `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `COREFERS_WITH`, `MENTIONS_POLICY` |
| `MembershipState` | `ACTIVE`, `SUPERSEDED` |
| `TransitionKind` | `ADD_MEMBER`, `REMOVE_MEMBER`, `MERGE`, `SPLIT`, `CORRECTION` |
| `TransitionState` | `PROPOSED`, `APPROVED`, `REJECTED`, `APPLYING`, `APPLIED` |
| `FixtureRole` | `CALIBRATION`, `HELD_OUT` |
| `PromotionDecision` | `PROMOTE_AUTO_LINK`, `REVIEW_ONLY`, `REJECT_POLICY` |
| `EntityReviewAction` | `APPROVE`, `REJECT` |
| `ResolutionPolicyState` | `DRAFT`, `CALIBRATING`, `REVIEW_ONLY`, `AUTO_LINK_PROMOTED`, `RETIRED`, `REJECTED` |
| `ResolutionFieldRole` | `TRUSTED_IDENTIFIER`, `EMAIL`, `PHONE`, `NAME`, `ADDRESS`, `DATE_OF_BIRTH`, `ORDER_NUMBER`, `TICKET_NUMBER`, `CUSTOMER_REFERENCE`, `ORDER_REFERENCE`, `EXTERNAL_REFERENCE`, `EVENT_TIME`, `AMOUNT`, `CURRENCY`, `SUBJECT`, `MENTION_KEY` |

## 4. Quy tắc toàn vẹn

- Quyết định của người không bị chạy lại ghi đè.
- Batch niêm phong bất biến.
- `normalized_output_id` là digest lát đầu ra M04, nối bằng checksum.
