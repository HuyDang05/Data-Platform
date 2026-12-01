# Thiết kế kỹ thuật: L2-M01 — Processing Workflow Orchestrator

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m01_processing_workflow`](../../src/data_platform/layer2_processing/m01_processing_workflow) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
public/v1, v2     hợp đồng (intake, steps, controls, projections, run outputs, snapshots)
application       ConsumeManifest, DispatchReadySteps, ApplyStepStatus, Start*, ControlRun, RecoverLeases
domain            snapshots (DAG), policy, máy trạng thái
infrastructure/db kho run/step, outbox, inbox
wiring/executors/             chuyển lệnh bước thành lời gọi module sở hữu
```

## 2. Cấu trúc mã nguồn

```text
layer2_processing/m01_processing_workflow/
  (gốc)                              composition
  application/                       models, propagation
  application/commands/              apply_step_status, consume_manifest, control_run, delete_process, dispatch_ready_steps, recover_leases, start_chunking_embedding, start_entity_resolution, start_quality_review, start_semantic_enrichment
  application/queries/               read_runs
  domain/                            decisions, errors, identifiers, intake, policy, routing, runs, snapshots, steps
  infrastructure/                    policy_catalog, recovery
  infrastructure/db/                 models, projections, repositories, unit_of_work
  infrastructure/messaging/          adapters, dispatcher, serialization
  ports/                             audit, clock, messaging, persistence, policy
  public/v1/                         common, controls, intake, projections, run_outputs, steps
  public/v2/                         references, review, snapshots, steps
  workers/                           registration, tasks
```

## 3. Luồng xử lý chính

```text
manifest → ConsumeManifest → snapshot DAG → DispatchReadySteps
        → worker module (M02/M03/…) → ApplyStepStatus → mở bước kế tiếp
        → (cổng thủ công) → Start<giai đoạn> → REPLAY → … → M08 completion → run kết thúc
```

Trạng thái run: `PLANNED → RUNNING → SUCCEEDED | FAILED | CANCELLED | QUARANTINED`, kèm
`PAUSE_REQUESTED/PAUSED` và `CANCEL_REQUESTED`.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Celery (hàng đợi `layer2.processing-workflow.v1`, `layer2.status.v1`)
- PostgreSQL `layer2_processing.m01_*`
- Transactional outbox/inbox

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_LAYER2_RUNTIME` | Bật runtime Layer 2 |
| `DATA_PLATFORM_CONTROL_WORKER_PROCESSES` | Số worker nhóm control |
| `DATA_PLATFORM_BROKER_VISIBILITY_TIMEOUT_SECONDS` | Cửa sổ chờ trong hàng đợi (14400 s) |

## 7. Quyết định thiết kế

- **REPLAY thay vì sửa run:** mỗi lần mở rộng/chạy lại tạo run kế tiếp, giữ nguyên bằng chứng cũ và không tính lại phần đã xong.
- **Cổng M05 thủ công theo cohort:** liên kết chéo nguồn cần tất cả nguồn đã chuẩn hóa mới đi một lượt có thứ tự.
- **Giới hạn 64 tham chiếu + digest cho M08:** giữ thông điệp nhỏ dù run có hàng chục nghìn bản ghi.

## 8. Phụ thuộc

- Dùng: L1-M03 (manifest, reference), public contract của M02–M08.
- Được dùng bởi: M02–M08 (nhận lệnh), gateway Layer 5 (trạng thái và điều khiển).
