# Mô hình dữ liệu: L3-M03 — Knowledge Graph Store

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer3_storage/m03_knowledge_graph`](../../src/data_platform/layer3_storage/m03_knowledge_graph) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Dữ liệu ở Neo4j (không có bảng SQL): node thực thể, cạnh quan hệ, node sổ migration `L3M03Migration`, biên nhận trang, membership theo manifest và scope.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `RunStatus` | `COMPLETED`, `PARTIAL`, `FAILED_RETRYABLE`, `FAILED_INTEGRITY` |
| `KnowledgeGraphStatus` | `NOT_CONFIGURED`, `WAITING_FOR_L3_M04`, `GRAPH_UNAVAILABLE`, `AVAILABLE` |
| `GraphErrorCode` | `INTEGRITY_CONFLICT`, `ENDPOINT_MISSING`, `ENDPOINT_TYPE_MISMATCH`, `RELATION_NOT_ALLOWED`, `MAPPING_UNKNOWN`, `MAPPING_DISABLED`, `UNAUTHORIZED`, `NOT_CONFIGURED`, `WAITING_FOR_L3_M04`, `GRAPH_UNAVAILABLE`, `VISIBILITY_LAG`, `STALE_PROJECTION`, `RECEIPT_MISMATCH`, `INVALID_CURSOR`, `BOUNDS_EXCEEDED` |
| `ReplayDecision` | `INSERT`, `UNCHANGED`, `CONFLICT` |
| `MembershipState` | `MATERIALIZED`, `CURRENT`, `HISTORICAL`, `REVOKED` |
| `QueryFamily` | `NEIGHBORS`, `PATH` |
| `Direction` | `OUTGOING`, `INCOMING`, `BOTH` |
| `EntityType` | `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION` |
| `RelationType` | `PLACED`, `RAISED_BY`, `CONCERNS_ORDER`, `MENTIONS`, `COREFERS_WITH`, `MENTIONS_POLICY` |

## 4. Vòng đời và quy tắc chuyển trạng thái

- Membership: `MATERIALIZED → CURRENT → HISTORICAL` hoặc `REVOKED`.

## 5. Quy tắc toàn vẹn

- Đầu mút phải phân giải đúng một lần trong batch niêm phong.
- Cùng identity khác nội dung → `L3-M03-INTEGRITY-CONFLICT`.
- Graph không sẵn sàng không chặn phát hành M08.
