# Mô hình dữ liệu: L2-M01 — Processing Workflow Orchestrator

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m01_processing_workflow`](../../src/data_platform/layer2_processing/m01_processing_workflow) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Bảng `m01_*` trong schema `layer2_processing` (migration `l2m01_0001` trở đi).

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer2_processing.m01_checkpoint_references` | 10 |  |
| `layer2_processing.m01_command_deliveries` | 12 |  |
| `layer2_processing.m01_control_commands` | 11 |  |
| `layer2_processing.m01_effect_receipt_links` | 7 |  |
| `layer2_processing.m01_inbox_records` | 14 |  |
| `layer2_processing.m01_orchestration_decisions` | 11 |  |
| `layer2_processing.m01_processing_runs` | 15 |  |
| `layer2_processing.m01_semantic_intake_keys` | 9 |  |
| `layer2_processing.m01_snapshot_assets` | 7 |  |
| `layer2_processing.m01_snapshot_edges` | 3 |  |
| `layer2_processing.m01_snapshot_nodes` | 6 |  |
| `layer2_processing.m01_step_artifact_links` | 6 |  |
| `layer2_processing.m01_step_evidence_links` | 6 |  |
| `layer2_processing.m01_step_runs` | 18 |  |
| `layer2_processing.m01_workflow_snapshots` | 11 |  |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer2_processing.m01_checkpoint_references`** — **checkpoint_reference_id** (UUID), organization_id (String), run_id (UUID), step_run_id (UUID), owner_module (String), checkpoint_version (String), checkpoint_id (String), checksum_sha256 (String), created_at (DateTime), domain_payload (LargeBinary)

**`layer2_processing.m01_command_deliveries`** — **delivery_id** (UUID), organization_id (String), command_id (UUID), step_run_id (UUID), command_digest (String), semantic_effect_key (String), attempt (Integer), fencing_token (BigInteger), state (String), publish_attempts (Integer), next_attempt_at (DateTime), domain_payload (LargeBinary)  
Ràng buộc duy nhất: (command_id)

**`layer2_processing.m01_control_commands`** — **organization_id** (String), **command_id** (UUID), command_digest (String), run_id (UUID), action (String), expected_revision (BigInteger), outcome (String), outcome_run_id (UUID), resulting_revision (BigInteger), completed_at (DateTime), domain_payload (LargeBinary)

**`layer2_processing.m01_effect_receipt_links`** — **organization_id** (String), **semantic_effect_key** (String), receipt_id (String), producer_module (String), command_id (UUID), checksum_sha256 (String), observed_at (DateTime)

**`layer2_processing.m01_inbox_records`** — **inbox_id** (UUID), organization_id (String), event_id (UUID), event_type (String), event_version (String), payload_digest (String), semantic_intake_key (String), delivery_count (Integer), outcome (String), reason_code (String), processing_run_id (UUID), first_received_at (DateTime), last_received_at (DateTime), domain_payload (LargeBinary)  
Ràng buộc duy nhất: (organization_id,event_id)

**`layer2_processing.m01_orchestration_decisions`** — **decision_id** (UUID), organization_id (String), run_id (UUID), step_run_id (UUID), kind (String), outcome (String), reason_code (String), actor (String), occurred_at (DateTime), correlation_id (UUID), causation_id (UUID)

**`layer2_processing.m01_processing_runs`** — **run_id** (UUID), organization_id (String), run_kind (String), semantic_intake_key (String), root_run_id (UUID), replay_of_run_id (UUID), snapshot_id (UUID), snapshot_checksum (String), state (String), revision (BigInteger), deadline_at (DateTime), attempts_consumed (Integer), created_at (DateTime), updated_at (DateTime), domain_payload (LargeBinary)

**`layer2_processing.m01_semantic_intake_keys`** — **organization_id** (String), **semantic_intake_key** (String), contract_major (Integer), source_id (UUID), config_version_id (UUID), manifest_id (UUID), manifest_version (Integer), original_run_id (UUID), created_at (DateTime)  
Ràng buộc duy nhất: (original_run_id)

**`layer2_processing.m01_snapshot_assets`** — **snapshot_id** (UUID), **asset_key** (String), organization_id (String), data_kind (String), mime_type (String), provider_version (String), route (String)

**`layer2_processing.m01_snapshot_edges`** — **snapshot_id** (UUID), **predecessor_node_key** (String), **successor_node_key** (String)

**`layer2_processing.m01_snapshot_nodes`** — **snapshot_id** (UUID), **node_key** (String), asset_key (String), target_module (String), operation (String), activation_mode (String)

**`layer2_processing.m01_step_artifact_links`** — **step_run_id** (UUID), **artifact_id** (UUID), organization_id (String), artifact_kind (String), artifact_version (Integer), checksum_sha256 (String)

**`layer2_processing.m01_step_evidence_links`** — **step_run_id** (UUID), **evidence_id** (UUID), organization_id (String), evidence_kind (String), checksum_sha256 (String), uri (String)

**`layer2_processing.m01_step_runs`** — **step_run_id** (UUID), organization_id (String), run_id (UUID), snapshot_id (UUID), node_key (String), state (String), revision (BigInteger), attempt (Integer), fencing_token (BigInteger), semantic_effect_key (String), lease_owner (String), lease_expires_at (DateTime), checkpoint_reference_id (UUID), effect_receipt_id (String), terminal_reason_code (String), blocked_by_step_run_id (UUID), updated_at (DateTime), domain_payload (LargeBinary)  
Ràng buộc duy nhất: (run_id,node_key)

**`layer2_processing.m01_workflow_snapshots`** — **snapshot_id** (UUID), organization_id (String), policy_id (String), policy_version (String), policy_checksum (String), snapshot_checksum (String), deadline_at (DateTime), max_attempts_per_step (Integer), max_total_attempts (Integer), sealed_at (DateTime), domain_payload (LargeBinary)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `ModuleId` | `L2-M02`, `L2-M03`, `L2-M04`, `L2-M05`, `L2-M06`, `L2-M07`, `L2-M08` |
| `ControlAction` | `PAUSE`, `RESUME`, `CANCEL`, `REPLAY` |
| `RunStateV1` | `PLANNED`, `RUNNING`, `PAUSE_REQUESTED`, `PAUSED`, `CANCEL_REQUESTED`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `QUARANTINED` |
| `StepOperation` | `INGEST_RECORDS`, `EXTRACT_DOCUMENT`, `NORMALIZE_DATA`, `RESOLVE_ENTITIES`, `EXTRACT_SEMANTICS`, `CHUNK_AND_EMBED`, `VALIDATE_QUALITY` |
| `ExactOwner` | `L2-M01`, `L2-M03`, `L2-M04`, `L2-M05`, `L2-M06`, `L2-M07`, `L2-M08` |
| `InputRole` | `NORMALIZATION_BATCH`, `ENTITY_RESOLUTION_BATCH`, `CONTEXT_SET`, `POLICY_BUNDLE`, `SCHEMA_ASSIGNMENT`, `MODEL_PROFILE`, `SEMANTIC_BATCH`, `CHUNK_POLICY`, `EMBEDDING_PROFILE`, `ACCESS_POLICY`, `QUALITY_RULE_BUNDLE`, `PRODUCER_SET`, `REVIEW_EFFECT_SET`, `FINAL_MANIFEST` |
| `SemanticDependencyProfile` | `M04_ONLY`, `M04_AND_M05` |
| `ChunkInputProfile` | `DOCUMENT_TEXT`, `RECORD_TEXT`, `SEMANTIC_TEXT` |

## 4. Vòng đời và quy tắc chuyển trạng thái

- Bước: `PENDING → READY → DISPATCHED → RUNNING → SUCCEEDED`, cùng `WAITING_REVIEW`,
  `REWORK_REQUIRED`, `RETRY_WAIT`, `SKIPPED`, `BLOCKED`, `FAILED`, `CANCELLED`, `QUARANTINED`.

## 5. Quy tắc toàn vẹn

- Snapshot đã tạo không đổi.
- Bước chỉ sẵn sàng khi mọi tiền nhiệm đã thành công.
- Trạng thái từ generation cũ bị từ chối (fence).
- Sự kiện/lệnh trùng ID với nội dung khác bị từ chối.
