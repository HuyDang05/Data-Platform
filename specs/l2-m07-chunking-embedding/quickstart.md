# Hướng dẫn chạy và kiểm chứng: L2-M07 — Chunking & Embedding

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m07_chunking_embedding`](../../src/data_platform/layer2_processing/m07_chunking_embedding) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python src/scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Chunks & Search** (`/outputs/chunks`); API `/api/management/v1/layer2/chunking-embedding/{readiness,summary,documents,search,…}`.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer2_processing/m07_chunking_embedding --no-cov -q
```
