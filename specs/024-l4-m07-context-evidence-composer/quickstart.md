# Hướng dẫn chạy và kiểm chứng: L4-M07 — Context & Evidence Composer

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4/context_evidence_composer`](../../src/data_platform/layer4/context_evidence_composer) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Chuẩn bị

Cài đặt môi trường, tệp `.env` và tệp bí mật theo [README mục 5](../../README.md#5-installation-and-configuration). Khởi động toàn hệ thống:

```powershell
uv run python scripts/dev_management.py
```

## 2. Kiểm chứng chức năng

Knowledge Query: xem mục Bằng chứng / Trích dẫn.

## 3. Chạy kiểm thử tự động

```powershell
uv run pytest tests/layer4/contract/context_evidence_composer --no-cov -q
uv run pytest tests/layer4/unit/context_evidence_composer --no-cov -q
uv run pytest tests/layer4/security/context_evidence_composer --no-cov -q
```
