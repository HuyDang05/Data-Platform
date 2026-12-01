# Mô hình dữ liệu: L2-M08 — Quality Validation, Review & Publication

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m08_quality_review`](../../src/data_platform/layer2_processing/m08_quality_review) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Báo cáo, kết quả luật, yêu cầu review, task, manifest, head, outbox, audit trong `layer2_processing.m08_*`.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m08_artifact_receipts` | 10 |  |
| `layer2_processing.m08_audit_log` | 10 |  |
| `layer2_processing.m08_evaluation_sessions` | 10 |  |
| `layer2_processing.m08_inbox` | 10 |  |
| `layer2_processing.m08_lifecycle_commands` | 10 |  |
| `layer2_processing.m08_manifest_heads` | 10 |  |
| `layer2_processing.m08_manifests` | 10 |  |
| `layer2_processing.m08_outbox` | 10 |  |
| `layer2_processing.m08_outcome_effects` | 10 |  |
| `layer2_processing.m08_publication_intents` | 10 |  |
| `layer2_processing.m08_quality_reports` | 10 |  |
| `layer2_processing.m08_retention_pins` | 10 |  |
| `layer2_processing.m08_review_decisions` | 10 |  |
| `layer2_processing.m08_review_leases` | 10 |  |
| `layer2_processing.m08_review_requirements` | 10 |  |
| `layer2_processing.m08_review_tasks` | 10 |  |
| `layer2_processing.m08_rule_adjudications` | 10 |  |
| `layer2_processing.m08_rule_bundles` | 10 |  |
| `layer2_processing.m08_rule_results` | 10 |  |
| `layer2_processing.m08_wait_sets` | 10 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m08_artifact_receipts`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_audit_log`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_evaluation_sessions`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_inbox`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_lifecycle_commands`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_manifest_heads`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_manifests`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_outbox`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_outcome_effects`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_publication_intents`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_quality_reports`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_retention_pins`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_review_decisions`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_review_leases`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_review_requirements`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_review_tasks`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_rule_adjudications`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_rule_bundles`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_rule_results`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

**`layer2_processing.m08_wait_sets`** — **organization_id** (String), **identity** (String), aggregate_id (String), state (String), checksum (String), revision (BigInteger), fence (BigInteger), next_attempt_at (DateTime), created_at (DateTime), safe_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,identity)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `EffectState` | `PENDING`, `APPLIED`, `FAILED` |
| `ManifestLifecycle` | `DRAFT`, `COMMITTING`, `FAILED_COMMIT`, `PUBLISHED`, `SUPERSEDED`, `REVOKED` |
| `GateDecision` | `PASS`, `REVIEW_REQUIRED`, `FAIL` |
| `RuleStatus` | `PASS`, `WARN`, `FAIL`, `NOT_APPLICABLE`, `ERROR` |
| `TaskState` | `OPEN`, `CLAIMED`, `APPROVED`, `EDITED`, `REJECTED`, `REWORK_REQUESTED`, `EXPIRED`, `CANCELLED`, `STALE` |
| `Dimension` | `COMPLETENESS`, `VALIDITY_SCHEMA`, `CONSISTENCY_REFERENTIAL`, `UNIQUENESS`, `TIMELINESS`, `EVIDENCE_SUPPORT`, `LINEAGE`, `POLICY_CONFIDENCE` |
| `WaiverPolicy` | `NEVER`, `AUTHORIZED_REVIEW` |
| `WaitStatus` | `OPEN`, `RESOLVED`, `CANCELLED` |
| `ArtifactGroupKind` | `RAW`, `CURATED`, `ENTITIES`, `SEMANTIC`, `CHUNKS`, `EMBEDDINGS` |
| `UnitKind` | `DOCUMENT`, `RECORDS` |
| `OwnerModule` | `L2-M05`, `L2-M06`, `L2-M07` |

## 4. Vòng đời và quy tắc chuyển trạng thái

- Gate: `PASS`, `REVIEW_REQUIRED`, `FAIL`. Manifest: bản mới thay bản cũ (`SUPERSEDED`); `completeness` `COMPLETE`/`PARTIAL`.

## 5. Quy tắc toàn vẹn

- Manifest bất biến.
- Head đổi bằng compare-and-swap.
- Quyết định review là cuối cùng, tạo phiên bản mới ở chủ sở hữu.
