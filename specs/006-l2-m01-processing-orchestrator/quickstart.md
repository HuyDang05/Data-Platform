# Hướng dẫn chạy và kiểm chứng: L2-M01 — Processing Workflow Orchestrator

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2/processing_workflow`](../../src/data_platform/layer2/processing_workflow) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Processing Runs** (`/pipeline/runs`), **Processing run details** (`/pipeline/runs/:runId`, có DAG) và
**Stage Orchestration** (`/pipeline/stages`). API: `/api/management/v1/layer2/runs/…`.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer2/contract/processing_workflow --no-cov -q
uv run pytest tests/layer2/integration/processing_workflow --no-cov -q
uv run pytest tests/layer2/performance/processing_workflow --no-cov -q
uv run pytest tests/layer2/security/processing_workflow --no-cov -q
uv run pytest tests/layer2/unit/processing_workflow --no-cov -q
```

## 4. Mã lỗi thường gặp

| Mã | Ý nghĩa / cách xử lý |
| --- | --- |
| `L2-M05-MULTI-SOURCE-REQUIRED` | Cần chọn run từ ít nhất hai nguồn khi mở M05. |
| `L2-M05-NORMALIZATION-INCOMPLETE` | Còn bước M04 chưa xong. |
| `L2-M01-READ-REFERENCE-EXPIRED` | Reference Layer 1 quá 24 h; dùng nút Send to processing ở trang chi tiết nguồn để cấp mới. |
| `L2-M01-ATTEMPT-BUDGET-EXHAUSTED` | Đã hết số lần thử; xem log và Retry/Restart. |
