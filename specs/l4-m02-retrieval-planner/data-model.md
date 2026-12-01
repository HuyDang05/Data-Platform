# Mô hình dữ liệu: L4-M02 — Retrieval Planner & Router

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m02_retrieval_planner`](../../src/data_platform/layer4_access/m02_retrieval_planner) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Không lưu dữ liệu.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `CapabilityState` | `AVAILABLE`, `DEGRADED`, `NOT_READY`, `UNSUPPORTED` |
| `CapabilityModality` | `CURATED`, `LEXICAL`, `DENSE`, `GRAPH`, `LINEAGE` |
| `ReasonCode` | `PLANNED`, `QUERY_AMBIGUOUS`, `UNSUPPORTED_CAPABILITY`, `UNSUPPORTED_RELATION_PATH`, `PROFILE_MISMATCH`, `FILTER_UNSUPPORTED`, `POLICY_CONTEXT_UNUSABLE`, `SNAPSHOT_UNUSABLE`, `BUDGET_UNSATISFIABLE`, `CONTRACT_UNSUPPORTED`, `AUTO_DENSE_OMITTED` |
| `DecisionStatus` | `PLANNED`, `NEEDS_DISAMBIGUATION`, `UNSUPPORTED_CAPABILITY`, `UNSUPPORTED_RELATION_PATH`, `PROFILE_MISMATCH`, `POLICY_CONTEXT_UNUSABLE`, `SNAPSHOT_UNUSABLE`, `BUDGET_UNSATISFIABLE` |
| `StepModality` | `STRUCTURED`, `LEXICAL`, `DENSE`, `GRAPH`, `LINEAGE` |
| `Necessity` | `REQUIRED`, `OPTIONAL` |
| `FailureBehavior` | `FAIL_PLAN`, `EMIT_PARTIAL_WARNING` |
| `OutputKind` | `ENTITY_REF`, `FACT_REF`, `CHUNK_REF`, `GRAPH_PATH_REF`, `EVIDENCE_REF`, `SOURCE_REF` |
| `QueryKind` | `EXACT_ENTITY`, `STRUCTURED_FILTER`, `RELEVANT_TEXT`, `TYPED_RELATIONSHIP`, `PROVENANCE`, `AMBIGUOUS_IDENTITY` |
| `QueryMode` | `AUTO`, `STRUCTURED`, `LEXICAL`, `DENSE`, `HYBRID`, `GRAPH`, `LINEAGE` |
| `EvidenceRequirement` | `FACT_ONLY`, `SOURCE_REQUIRED`, `PATH_REQUIRED`, `DISCOVERY_ONLY` |
| `EntityKind` | `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION`, `MANIFEST`, `ARTIFACT`, `CHUNK`, `CLAIM`, `CATALOG_OBJECT`, `SOURCE_REFERENCE` |
| `SelectorMode` | `CURRENT`, `PINNED_MANIFEST` |
| `Modality` | `CURATED`, `STRUCTURED`, `LEXICAL`, `DENSE`, `GRAPH`, `LINEAGE` |
| `Classification` | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| `FilterDimension` | `SCOPE`, `ASSET`, `SOURCE`, `DOCUMENT`, `DOCUMENT_TYPE`, `CLASSIFICATION`, `FIELD`, `ROW_POLICY`, `ENTITY_TYPE`, `RELATION_TYPE` |

## 4. Quy tắc toàn vẹn

- Cùng đầu vào cùng kế hoạch.
