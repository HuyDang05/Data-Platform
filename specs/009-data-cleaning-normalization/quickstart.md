# Hướng dẫn chạy và kiểm chứng: L2-M04 — Data Cleaning & Normalization

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2/cleaning_normalization`](../../src/data_platform/layer2/cleaning_normalization) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

**Processing run details** → tab Output (tóm tắt chuẩn hóa); **Policies** `/governance/policies?policy=m04`.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer2/contract/cleaning_normalization --no-cov -q
uv run pytest tests/layer2/integration/cleaning_normalization --no-cov -q
uv run pytest tests/layer2/security/cleaning_normalization --no-cov -q
uv run pytest tests/layer2/unit/cleaning_normalization --no-cov -q
```
