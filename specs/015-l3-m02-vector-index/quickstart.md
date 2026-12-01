# Hướng dẫn chạy và kiểm chứng: L3-M02 — Vector Index

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3/vector_index`](../../src/data_platform/layer3/vector_index) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Knowledge Query mode `HYBRID` trên scope file; **Knowledge Store Sync** xem trạng thái store.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer3/architecture --no-cov -q
uv run pytest tests/layer3/contract/vector_index --no-cov -q
uv run pytest tests/layer3/e2e/checkpoints --no-cov -q
uv run pytest tests/layer3/integration/vector_index --no-cov -q
uv run pytest tests/layer3/performance/vector_index --no-cov -q
uv run pytest tests/layer3/security/vector_index --no-cov -q
uv run pytest tests/layer3/unit/vector_index --no-cov -q
```
