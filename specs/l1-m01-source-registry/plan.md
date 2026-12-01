# Thiết kế kỹ thuật: L1-M01 — Source Registry & Connection Configuration

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m01_source_registry`](../../src/data_platform/layer1_integration/m01_source_registry) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

Kiến trúc ports-and-adapters:

```text
api (FastAPI) → application/commands, queries → domain (Source, SourceConfigVersion, policies)
                         │
                         └→ application/ports → infrastructure (SQLAlchemy, vault Fernet, outbox)
```

`domain` không phụ thuộc framework. `composition.py` của module nối các port với adapter thật.

## 2. Cấu trúc mã nguồn

```text
layer1_integration/m01_source_registry/
  (gốc)                              composition
  api/                               config_routes, dependencies, errors, lifecycle_routes, router, schemas, source_routes
  application/                       authorization, idempotency, models, projections
  application/commands/              _adapter_pin, _connector_policy, _support, archive_source, create_archive_confirmation, create_config_version, disable_source, publish_config_version, register_source, update_source
  application/ports/                 facts, persistence, publication, runtime
  application/queries/               history, sources
  domain/                            canonicalization, configuration, endpoints, enums, errors, events, identifiers, policies, scopes, source
  infrastructure/                    credentials, outbox_dispatcher, uuid7
  infrastructure/db/                 archive_confirmations, audit_repository, command_receipts, external_projections, m03_gateway, mappers, models, outbox_repository, query_repository, source_repository, unit_of_work
```

## 3. Luồng xử lý chính

**Phát hành cấu hình** (do L1-M03 điều phối trong một transaction):

```text
candidate được duyệt → kiểm cổng phát hành → M01: config DRAFT → VALIDATED → PUBLISHED
                    → M03: ghi source manifest + read reference → outbox → receipt
```

## 4. Giao diện lập trình

Tiền tố: `/api/v1/sources`

| Phương thức | Đường dẫn | File |
| --- | --- | --- |
| POST | `/{source_id}/config-versions` | api/config_routes.py |
| GET | `/{source_id}/config-versions` | api/config_routes.py |
| GET | `/{source_id}/config-versions/{version_no}` | api/config_routes.py |
| POST | `/{source_id}/config-versions/{version_no}/actions/publish` | api/config_routes.py |
| POST | `/{source_id}/actions/disable` | api/lifecycle_routes.py |
| POST | `/{source_id}/archive-confirmations` | api/lifecycle_routes.py |
| POST | `/{source_id}/actions/archive` | api/lifecycle_routes.py |
| GET | `/{source_id}/audit-events` | api/lifecycle_routes.py |
| POST | `/` | api/source_routes.py |
| GET | `/` | api/source_routes.py |
| GET | `/{source_id}` | api/source_routes.py |
| PATCH | `/{source_id}` | api/source_routes.py |

## 5. Công nghệ

- FastAPI + Pydantic v2 cho API và kiểm tra đầu vào.
- SQLAlchemy 2 / PostgreSQL, schema `layer1_integration`, tiền tố bảng `m01_`; Alembic.
- `cryptography` Fernet cho vault credential.
- UUIDv7 làm khóa (sắp xếp theo thời gian).

## 6. Cấu hình

| Biến | Ý nghĩa |
| --- | --- |
| `DATA_PLATFORM_CREDENTIAL_STORE_ROOT` | Thư mục vault credential đã mã hóa |
| `DATA_PLATFORM_SECRET_ROOT` | Thư mục chứa file bí mật của hệ thống |
| `DATA_PLATFORM_OPERATIONAL_*` | Kết nối PostgreSQL vận hành |

## 7. Quyết định thiết kế

- **Cấu hình bất biến, có phiên bản:** thay đổi endpoint/scope tạo phiên bản mới, nên manifest đã phát hành luôn truy được đúng cấu hình đã dùng.
- **Tham chiếu credential thay vì giá trị:** cho phép xoay credential mà không đổi lịch sử, và không rò bí mật qua log/API.
- **Chia lifecycle nguồn và lifecycle cấu hình:** một nguồn `ACTIVE` có thể đang có một bản `DRAFT` mới mà không ảnh hưởng bản đang chạy.

## 8. Phụ thuộc

- Dùng: `foundation` (cấu hình, DB, audit), `shared` (lỗi, kiểu chung), catalog adapter của L1-M02 để ghim adapter.
- Được dùng bởi: L1-M03 (validate/discover/publish), gateway Layer 5.
