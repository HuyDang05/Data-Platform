# Mô hình dữ liệu: L4-M08 — Access Policy Enforcement

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m08_access_policy`](../../src/data_platform/layer4_access/m08_access_policy) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu bảng.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `StoreRole` | `analyst`, `curated-reader`, `curated-auditor`, `retrieval-reader`, `vector-reader`, `vector-auditor`, `GRAPH_READ`, `admin`, `ADMIN` |
| `Decision` | `DENY`, `ALLOW`, `ALLOW_WITH_MASKING` |
| `FinalStatus` | `DENIED`, `INSUFFICIENT`, `PARTIAL`, `NO_MATCH`, `ANSWERED` |
| `FilterDimension` | `SCOPE`, `ASSET`, `SOURCE`, `CLASSIFICATION`, `ROW`, `FIELD`, `MANIFEST` |
| `FilterStage` | `PRE_LIMIT`, `PRE_TOP_K`, `PRE_PATH` |
| `CapabilityStatus` | `SUPPORTED`, `UNSUPPORTED`, `NOT_READY` |
| `EvidenceClassification` | `LOCAL_CANDIDATE`, `REAL_SAME_SHA` |
| `AuthorityState` | `STILL_ELIGIBLE`, `CHANGED`, `REVOKED`, `UNVERIFIABLE` |

## 4. Quy tắc toàn vẹn

- Từ chối mặc định.
- Giá trị cần che không rời hệ thống.
