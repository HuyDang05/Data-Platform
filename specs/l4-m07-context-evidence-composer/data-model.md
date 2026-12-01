# Mô hình dữ liệu: L4-M07 — Context & Evidence Composer

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m07_context_evidence_composer`](../../src/data_platform/layer4_access/m07_context_evidence_composer) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu dữ liệu.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `ReasonCode` | `POLICY_CONTEXT_UNUSABLE`, `INTEGRITY_REJECTED`, `REQUIRED_DEPENDENCY_BLOCKED`, `DEADLINE_EXCEEDED`, `CAPABILITY_NOT_READY`, `EDGE_EVIDENCE_MISSING`, `LINEAGE_INCOMPLETE`, `OPTIONAL_DEPENDENCY_DEGRADED` |
| `FieldState` | `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `OwnerCategory` | `L4_M01`, `L4_M02`, `L4_M03`, `L4_M04`, `L4_M05`, `L4_M06`, `L4_M07`, `L4_M08`, `PLATFORM` |
| `EvidenceKind` | `STRUCTURED_ITEM`, `SEMANTIC_FACT`, `SEMANTIC_CHUNK`, `GRAPH_NODE`, `GRAPH_RELATION`, `GRAPH_PATH`, `LINEAGE_CHAIN`, `CITATION_SOURCE` |
| `ContentStatus` | `ANSWERED`, `PARTIAL`, `NO_MATCH`, `INSUFFICIENT_EVIDENCE`, `NEEDS_DISAMBIGUATION`, `NOT_APPLICABLE` |
| `ExecutionDisposition` | `COMPOSED`, `REQUIRED_DEPENDENCY_BLOCKED`, `INTEGRITY_REJECTED`, `POLICY_CONCEAL_REQUIRED`, `DEADLINE_EXCEEDED` |

## 4. Quy tắc toàn vẹn

- Mọi claim có trích dẫn hoặc gap.
