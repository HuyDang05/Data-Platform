# Mô hình dữ liệu: L4-M06 — Metadata & Lineage Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m06_metadata_lineage_retriever`](../../src/data_platform/layer4_access/m06_metadata_lineage_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu dữ liệu.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `SelectorMode` | `CURRENT`, `PINNED_MANIFEST` |
| `CapabilityState` | `AVAILABLE`, `DEGRADED`, `NOT_READY`, `UNSUPPORTED` |
| `FilterState` | `SUPPORTED_PRE_READ`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY` |
| `Completeness` | `COMPLETE`, `PARTIAL`, `MISSING` |
| `OutcomeStatus` | `SUCCEEDED_COMPLETE`, `SUCCEEDED_PARTIAL`, `NOT_FOUND`, `NOT_READY`, `DENIED`, `POLICY_FILTER_UNSUPPORTED`, `SNAPSHOT_MISMATCH`, `STALE_PIN`, `REVOKED`, `RECEIPT_NOT_COMPLETED`, `REFERENCE_MISSING`, `CHECKSUM_MISMATCH`, `STORE_UNAVAILABLE`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED`, `RETRY_WHOLE_REQUEST` |
| `ExecutionState` | `RECEIVED`, `VALIDATING_CONTEXT`, `CHECKING_CAPABILITY`, `MAPPING`, `READING`, `VALIDATING_PRODUCER`, `CLASSIFYING`, `PROJECTING`, `TERMINAL` |
| `ReferenceKind` | `ARTIFACT`, `RECORD`, `FACT`, `CHUNK`, `DOCUMENT_ELEMENT`, `GRAPH_NODE`, `GRAPH_RELATION`, `CITATION`, `CATALOG_OBJECT`, `SOURCE_REFERENCE` |
| `Availability` | `PRESENT`, `NOT_PROVIDED`, `NOT_APPLICABLE` |
| `AuthorityStatus` | `SUCCEEDED`, `STILL_ELIGIBLE`, `RETRY_WHOLE_REQUEST`, `NOT_FOUND`, `NOT_READY`, `DENIED`, `STALE_PIN`, `REVOKED`, `RECEIPT_NOT_COMPLETED`, `CHECKSUM_MISMATCH`, `STORE_UNAVAILABLE`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `Retryability` | `NOT_RETRYABLE`, `RETRY_AFTER_CONTEXT_CHANGE`, `RETRY_AFTER_DEPENDENCY_READY` |
| `OwnerCategory` | `L4_M01`, `L4_M02`, `L4_M06`, `L4_M08`, `L3_M04`, `PLATFORM` |
| `ClaimKind` | `PDF_CITATION`, `MONGO_RECORD`, `SEMANTIC_FACT`, `VECTOR_CHUNK`, `GRAPH_NODE`, `GRAPH_RELATION`, `CATALOG_METADATA` |
| `ResultStatus` | `SUCCEEDED_COMPLETE`, `SUCCEEDED_PARTIAL`, `NOT_FOUND`, `DENIED`, `POLICY_FILTER_UNSUPPORTED`, `SNAPSHOT_MISMATCH`, `STALE_PIN`, `REVOKED`, `RECEIPT_NOT_COMPLETED`, `REFERENCE_MISSING`, `CHECKSUM_MISMATCH`, `STORE_UNAVAILABLE`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED` |

## 4. Quy tắc toàn vẹn

- Phản hồi chỉ được trả sau khi kiểm lại snapshot.
