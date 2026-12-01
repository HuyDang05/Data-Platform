# Thiết kế kỹ thuật: L4-M01 — Unified Access

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m01_unified_access`](../../src/data_platform/layer4_access/m01_unified_access) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
transport/rest.py → application (orchestration) → ports
        identity · policy (M08) · snapshot (M06) · planner (M02) · retrievers (M03–M06) · composer (M07) · audit · quota
wiring/ nối các port tới module thật
```

## 2. Cấu trúc mã nguồn

```text
layer4_access/m01_unified_access/
  (gốc)                              composition
  application/                       capability, execute_query, mapping
  domain/                            errors, lifecycle, limits, outcomes, requests, snapshots
  infrastructure/                    audit, cursor_codec, identity, m04_heads, quota, readiness
  ports/                             audit, composer, cursor, heads, identity, planner, policy, quota, retrievers, runtime
  public/v1/                         audit, capability, common, errors, query, response
  transport/                         rest
```

## 3. Luồng xử lý chính

identity → quota → PRE → heads → plan → retrieval → compose → POST → revalidate → audit ack → release.

## 4. Giao diện lập trình

Tiền tố: `/api/knowledge/v1`

| Phương thức | Đường dẫn | File |
| --- | --- | --- |
| GET | `/capabilities` | transport/rest.py |
| POST | `/query` | transport/rest.py |

## 5. Công nghệ

- FastAPI
- Pydantic contracts DRAFT/ACCEPTED_LOCAL
- Cursor ký bằng khóa trong file

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` | Bật (cần L3-M04 và L3-M01) |
| `…_CURSOR_KEY_FILE`, `…_ORGANIZATION_ID`, `…_ROLES`, `…_DEADLINE_SECONDS` | Khóa, danh tính, hạn |
| `DATA_PLATFORM_LAYER4_AUDIT_JOURNAL_FILE` | Nhật ký audit |

## 7. Quyết định thiết kế

- **Một đường vào duy nhất** để chính sách và audit không bị bỏ qua. - **Identity do server sở hữu.** - **Bật rõ ràng:** thiếu phụ thuộc thì khởi động thất bại.

## 8. Phụ thuộc

- Dùng: L4-M02…M08, L3. - Được dùng bởi: gateway Layer 5, client REST.
