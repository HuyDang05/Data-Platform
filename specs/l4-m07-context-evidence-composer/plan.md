# Thiết kế kỹ thuật: L4-M07 — Context & Evidence Composer

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m07_context_evidence_composer`](../../src/data_platform/layer4_access/m07_context_evidence_composer) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
adapters → composer (domain) → public/v1
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m07_context_evidence_composer/
  (gốc)                              composition
  application/                       compose_evidence, ports
  domain/                            assertions, canonicalization, conflicts, errors, evidence, fingerprint, identity, status, values
  infrastructure/                    m02_plan, m03_structured, m04_semantic, m05_graph, m06_lineage, m08_context, m08_post
  public/v1/                         common, context, request
```

## 3. Luồng xử lý chính

Adapter → gom/loại trùng → gắn citation → liệt kê gap → context.

## 4. Giao diện lập trình

Module không mở API HTTP riêng.

## 5. Công nghệ

- Python thuần

## 6. Cấu hình

Không có biến riêng.

## 7. Quyết định thiết kế

- **Gap tường minh thay vì lấp:** tránh trả lời thiếu căn cứ.

## 8. Phụ thuộc

- Dùng: kết quả M03–M06. - Được dùng bởi: M01, M08 (POST).
