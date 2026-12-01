# Mô hình dữ liệu: L4-M03 — Structured Data Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m03_structured_retriever`](../../src/data_platform/layer4_access/m03_structured_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu dữ liệu.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `CuratedCallStatus` | `OK`, `NOT_FOUND`, `ACCESS_DENIED`, `FILTER_UNSUPPORTED`, `SNAPSHOT_MISMATCH`, `CURSOR_INVALID`, `NOT_READY`, `FAILED` |
| `FilterDimension` | `ORGANIZATION`, `SCOPE`, `ASSET`, `PRINCIPAL`, `PURPOSE`, `POLICY`, `SOURCE`, `ROW`, `FIELD`, `CLASSIFICATION` |
| `CapabilityState` | `SUPPORTED`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY` |
| `EnforcementPoint` | `PRE_LIMIT_PAGE`, `NONE` |
| `RetrievalStatus` | `SUCCESS`, `NO_MATCH`, `ACCESS_DENIED`, `FILTER_UNSUPPORTED`, `SNAPSHOT_MISMATCH`, `CURSOR_INVALID`, `DEPENDENCY_NOT_READY`, `FAILED`, `INTEGRITY_FAILURE`, `BUDGET_EXCEEDED`, `DEADLINE_EXCEEDED`, `CANCELLED` |
| `ReasonCode` | `INVALID_CONTEXT`, `INVALID_DIRECTIVE`, `FILTER_UNSUPPORTED`, `CAPABILITY_NOT_READY`, `SNAPSHOT_MISMATCH`, `CURSOR_INVALID`, `RESPONSE_INTEGRITY`, `ACCESS_DENIED`, `BUDGET_EXCEEDED`, `DEADLINE_EXCEEDED`, `CANCELLED`, `DEPENDENCY_FAILURE` |
| `Retryability` | `NEVER`, `RETRY_SAME_CONTEXT`, `RETRY_AFTER_DEPENDENCY_READY`, `REPLAN_REQUIRED` |
| `Necessity` | `REQUIRED`, `OPTIONAL` |
| `FailureBehavior` | `FAIL_PLAN`, `EMIT_PARTIAL_WARNING` |
| `ExecutionState` | `RECEIVED`, `CONTEXT_VALIDATED`, `CAPABILITY_VALIDATED`, `CALL_STARTED`, `RESPONSE_RECEIVED`, `TERMINAL` |
| `FieldState` | `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED` |
| `ValueKind` | `TEXT`, `BOOLEAN`, `INTEGER`, `DECIMAL`, `DATE`, `LOCAL_TIME`, `LOCAL_DATETIME`, `OFFSET_DATETIME`, `INSTANT`, `DURATION`, `EMAIL`, `PHONE`, `CUSTOMER_CODE`, `ENUM`, `MONEY`, `QUANTITY`, `ARRAY`, `OBJECT` |
| `LineageState` | `VERIFIED`, `UNVERIFIED_REFERENCE` |
| `SelectorMode` | `CURRENT`, `PINNED_MANIFEST` |
| `QueryKind` | `GET_ENTITY`, `LIST_RECORDS`, `LIST_FACTS`, `LIST_DOCUMENT_ELEMENTS`, `LIST_MEMBERS`, `LIST_RELATIONS`, `LIST_ENTITY_RECORDS` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `ResultStatus` | `SUCCEEDED`, `NO_MATCH_IN_AUTHORIZED_SNAPSHOT`, `ACCESS_DENIED`, `POLICY_FILTER_UNSUPPORTED`, `SNAPSHOT_MISMATCH`, `CURSOR_INVALID`, `DEPENDENCY_NOT_READY`, `DEPENDENCY_FAILED`, `INTEGRITY_MISMATCH`, `BUDGET_EXHAUSTED`, `DEADLINE_EXCEEDED` |

## 4. Quy tắc toàn vẹn

- Không có hit khi không đủ gate.
