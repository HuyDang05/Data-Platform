# Mô hình dữ liệu: L4-M01 — Unified Access

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m01_unified_access`](../../src/data_platform/layer4_access/m01_unified_access) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không sở hữu bảng. Sổ audit là file JSONL.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `CapabilityName` | `CURATED`, `VECTOR`, `GRAPH`, `LINEAGE`, `POLICY` |
| `AttemptState` | `RECEIVED`, `VALIDATED`, `PRINCIPAL_VERIFIED`, `PRE_AUTHORIZED`, `SNAPSHOTS_PINNED`, `PLANNED`, `EXECUTING`, `COMPOSED`, `POST_AUTHORIZED`, `REVALIDATED`, `AUDIT_ACKNOWLEDGED`, `RELEASED`, `REJECTED`, `FAILED`, `DEADLINE_EXCEEDED`, `CANCELLED` |
| `Requirement` | `REQUIRED`, `OPTIONAL` |
| `BranchState` | `SUCCEEDED`, `EMPTY`, `FAILED`, `TIMED_OUT`, `UNSUPPORTED` |
| `SafeErrorCode` | `L4_AUTH_REQUIRED`, `L4_ACCESS_DENIED`, `L4_POLICY_UNAVAILABLE`, `L4_INVALID_REQUEST`, `L4_BUDGET_EXCEEDED`, `L4_RATE_LIMITED`, `L4_SNAPSHOT_UNAVAILABLE`, `L4_SNAPSHOT_REVOKED`, `L4_PIN_STALE`, `L4_CURSOR_INVALID`, `L4_FILTER_UNSUPPORTED`, `L4_STORE_UNAVAILABLE`, `L4_EVIDENCE_GAP`, `L4_AUDIT_UNAVAILABLE`, `L4_DEADLINE_EXCEEDED`, `L4_INTERNAL_ERROR` |

## 4. Quy tắc toàn vẹn

- Không release khi thiếu xác nhận audit.
- Từ chối không kích hoạt truy xuất.
