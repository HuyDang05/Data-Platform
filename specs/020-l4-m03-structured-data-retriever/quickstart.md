# Hướng dẫn chạy và kiểm chứng: L4-M03 — Structured Data Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4/structured_retriever`](../../src/data_platform/layer4/structured_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Knowledge Query mode `STRUCTURED`.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer4/contract/structured_retriever --no-cov -q
uv run pytest tests/layer4/unit/structured_retriever --no-cov -q
```
