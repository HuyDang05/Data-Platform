# Mô hình dữ liệu: L4-M05 — Knowledge Graph Retriever

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m05_graph_retriever`](../../src/data_platform/layer4_access/m05_graph_retriever) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu dữ liệu.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `GraphReadStatus` | `READY`, `NOT_READY`, `DENIED`, `UNAVAILABLE` |
| `FilterDimension` | `ORGANIZATION`, `SCOPE`, `ENTITY_TYPE`, `RELATION_TYPE`, `DIRECTION`, `ASSET`, `SOURCE`, `DOCUMENT`, `DOCUMENT_TYPE`, `CLASSIFICATION`, `FIELD`, `ROW_POLICY`, `PURPOSE` |
| `ProofState` | `SUPPORTED_PRE_TRAVERSAL`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY` |
| `ReasonCode` | `CAPABILITY_NOT_READY`, `FILTER_UNSUPPORTED`, `RELATION_PATH_UNSUPPORTED`, `VISIBILITY_MISMATCH`, `TENANT_MISMATCH`, `INTEGRITY_MISMATCH`, `EDGE_EVIDENCE_GAP`, `CURSOR_INVALID`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED`, `CANCELLED`, `ACCESS_DENIED`, `DEPENDENCY_UNAVAILABLE` |
| `ResultStatus` | `SUCCEEDED`, `NO_MATCH`, `DENIED`, `NOT_READY`, `FAILED`, `UNSUPPORTED_RELATION_PATH`, `POLICY_FILTER_UNSUPPORTED`, `VISIBILITY_MISMATCH`, `TENANT_MISMATCH`, `INTEGRITY_MISMATCH`, `EVIDENCE_GAP`, `CURSOR_INVALID`, `DEADLINE_EXCEEDED`, `BUDGET_EXHAUSTED`, `CANCELLED` |
| `ProducerStatus` | `READY`, `NOT_READY`, `DENIED`, `UNAVAILABLE`, `NOT_CALLED` |
| `EntityType` | `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION` |
| `RelationType` | `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `COREFERS_WITH`, `MENTIONS_POLICY` |
| `Direction` | `OUTGOING`, `INCOMING`, `BOTH` |
| `QueryFamily` | `NEIGHBORS`, `PATH` |
| `Necessity` | `REQUIRED`, `OPTIONAL` |
| `SelectorMode` | `CURRENT`, `PINNED_MANIFEST` |
| `MembershipState` | `CURRENT`, `HISTORICAL` |
| `TraversalOrientation` | `FORWARD`, `REVERSE` |
| `EvidenceCompleteness` | `COMPLETE`, `NODE_POINTERS_ONLY`, `EDGE_POINTER_MISSING`, `LINEAGE_PENDING` |
| `FilterProofState` | `SUPPORTED_PRE_TRAVERSAL`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY` |

## 4. Quy tắc toàn vẹn

- PINNED không bao giờ rơi về current.
