# Mô hình dữ liệu: L4-M04 — Semantic / Vector Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m04_semantic_retriever`](../../src/data_platform/layer4_access/m04_semantic_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu dữ liệu.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `SearchStatus` | `OK`, `DENIED`, `NOT_READY`, `FAILED` |
| `BranchStatus` | `OK`, `DENIED`, `NOT_READY`, `FAILED`, `PROFILE_MISMATCH`, `VISIBILITY_MISMATCH`, `QUERY_INVALID`, `INTEGRITY_MISMATCH`, `DEADLINE_EXCEEDED` |
| `FilterDimension` | `ASSET`, `DOCUMENT`, `DOCUMENT_TYPE`, `CLASSIFICATION`, `SOURCE`, `ROW_POLICY`, `FIELD`, `PURPOSE` |
| `ProofState` | `SUPPORTED_PRE_RANK`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY` |
| `RetrievalStatus` | `SUCCEEDED`, `NO_MATCH`, `DENIED`, `NOT_READY`, `FAILED`, `PROFILE_MISMATCH`, `VISIBILITY_MISMATCH`, `QUERY_INVALID`, `TENANT_MISMATCH`, `POLICY_FILTER_UNSUPPORTED`, `INTEGRITY_MISMATCH`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED`, `CANCELLED` |
| `ReasonCode` | `INVALID_CONTEXT`, `POLICY_FILTER_UNSUPPORTED`, `PREPARATION_NOT_READY`, `PROFILE_MISMATCH`, `QUERY_INVALID`, `ACCESS_DENIED`, `TENANT_MISMATCH`, `VISIBILITY_MISMATCH`, `RESPONSE_INTEGRITY`, `DEPENDENCY_FAILURE`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED`, `CANCELLED` |
| `Retryability` | `NEVER`, `WITHIN_DEADLINE`, `AFTER_DEPENDENCY_READY`, `REPLAN_REQUIRED` |
| `Modality` | `LEXICAL`, `DENSE` |
| `SemanticMode` | `LEXICAL`, `DENSE`, `HYBRID` |
| `Necessity` | `REQUIRED`, `OPTIONAL` |
| `SelectorMode` | `CURRENT`, `PINNED_MANIFEST` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `SearchPath` | `EXACT`, `HNSW_STRICT_ITERATIVE`, `HNSW_BOUNDED_WITH_EXACT_FALLBACK` |
| `FilterProofState` | `SUPPORTED_PRE_RANK`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY` |
| `ResultStatus` | `SUCCEEDED`, `NO_MATCH`, `DENIED`, `NOT_READY`, `FAILED`, `PROFILE_MISMATCH`, `VISIBILITY_MISMATCH`, `QUERY_INVALID`, `TENANT_MISMATCH`, `POLICY_FILTER_UNSUPPORTED`, `INTEGRITY_MISMATCH`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED`, `CANCELLED` |

## 4. Quy tắc toàn vẹn

- Chỉ hợp nhất một lần.
