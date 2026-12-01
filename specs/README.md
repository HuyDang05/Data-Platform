# Tài liệu đặc tả theo module

> Cập nhật **2026-12-01** theo mã nguồn hiện tại (as-built). Khi tài liệu và mã nguồn khác nhau, mã
> nguồn và test là chuẩn. Tổng quan toàn hệ thống:
> [docs/architecture/system-overview.md](../docs/architecture/system-overview.md).

Mỗi thư mục gồm:

| Tệp | Nội dung |
| --- | --- |
| `spec.md` | Vai trò, phạm vi, kịch bản, yêu cầu chức năng/phi chức năng, đầu vào–ra, hạn chế |
| `plan.md` | Kiến trúc, cấu trúc mã nguồn, luồng xử lý, API, công nghệ, cấu hình, quyết định thiết kế |
| `data-model.md` | Bảng cơ sở dữ liệu và cột (sinh từ SQLAlchemy metadata), trạng thái, bất biến |
| `quickstart.md` | Cách chạy, kiểm chứng trên giao diện, lệnh kiểm thử, mã lỗi |
| `research.md` | Nghiên cứu phương án ở giai đoạn thiết kế, kèm ghi chú khác biệt so với hiện thực |
| `contracts/` | Hợp đồng có phiên bản (JSON Schema, OpenAPI, ví dụ) được test và `verify_contracts.py` dùng |

## Danh mục module

| Thư mục | Module | Vai trò |
| --- | --- | --- |
| [001](001-l1-m01-source-registry/spec.md) | L1-M01 Source Registry | Đăng ký nguồn, cấu hình có phiên bản, vault credential |
| [002](002-l1-m02-connector-adapters/spec.md) | L1-M02 Connector Adapters | Catalog connector, adapter MongoDB / Google Drive |
| [003](003-l1-m03-validation-discovery/spec.md) | L1-M03 Validation & Discovery | Kiểm tra, khám phá, duyệt, phát hành source manifest |
| [004](004-l5-m01-management-gateway/spec.md) | L5-M01 Management Gateway | API quản trị an toàn cho trình duyệt |
| [005](005-l5-m02-management-web-app/spec.md) | L5 Control Plane (web app) | 30 màn hình vận hành |
| [006](006-l2-m01-processing-orchestrator/spec.md) | L2-M01 Orchestrator | Run, DAG, cổng thủ công, phục hồi |
| [007](007-l2-m02-database-api-mcp-ingestion/spec.md) | L2-M02 Ingestion | Nạp bản ghi thành raw envelope |
| [008](008-l2-m03-document-content-extraction/spec.md) | L2-M03 Document Extraction | Trích xuất PDF / DOCX / TXT |
| [009](009-data-cleaning-normalization/spec.md) | L2-M04 Normalization | Làm sạch, chuẩn hóa, lineage |
| [010](010-entity-resolution-linkage/spec.md) | L2-M05 Entity Resolution | Thực thể chuẩn, liên kết chéo nguồn |
| [011](011-l2-m06-semantic-enrichment/spec.md) | L2-M06 Semantic Enrichment | Luật + Gemini tùy chọn |
| [012](012-l2-m07-chunking-embedding/spec.md) | L2-M07 Chunking & Embedding | BM25 và `bge-m3` |
| [013](013-l2-m08-quality-review-publication/spec.md) | L2-M08 Quality & Publication | 18 luật chất lượng, review, manifest |
| [014](014-l3-m01-curated-data-store/spec.md) | L3-M01 Curated Store | Kho dữ liệu tuyển chọn |
| [015](015-l3-m02-vector-index/spec.md) | L3-M02 Vector Index | pgvector, tìm lexical/dense |
| [016](016-l3-m03-knowledge-graph/spec.md) | L3-M03 Knowledge Graph | Neo4j |
| [017](017-l3-m04-metadata-evidence-lineage-store/spec.md) | L3-M04 Metadata & Lineage | Catalog, receipt, head, lineage |
| [018](018-l4-m01-unified-access/spec.md) | L4-M01 Unified Access | API truy xuất tri thức |
| [019](019-l4-m02-retrieval-planner/spec.md) | L4-M02 Planner | Lập kế hoạch theo luật |
| [020](020-l4-m03-structured-data-retriever/spec.md) | L4-M03 Structured Retriever | Truy xuất có cấu trúc |
| [021](021-l4-m04-semantic-vector-retriever/spec.md) | L4-M04 Semantic Retriever | Lexical / dense / hybrid (RRF) |
| [022](022-l4-m05-knowledge-graph-retriever/spec.md) | L4-M05 Graph Retriever | Truy xuất đồ thị |
| [023](023-l4-m06-metadata-lineage-retriever/spec.md) | L4-M06 Lineage Retriever | Snapshot và lineage |
| [024](024-l4-m07-context-evidence-composer/spec.md) | L4-M07 Composer | Ghép bằng chứng, trích dẫn |
| [025](025-l4-m08-access-policy-enforcement/spec.md) | L4-M08 Access Policy | Chính sách truy cập, che PII |

## Luồng liên kết giữa các module

```text
001/002/003 (đăng ký → kiểm tra → phát hành manifest)
   → 006 điều phối → 007 | 008 → 009 → 010 → 011 → 012 → 013 (manifest phát hành)
   → 017 đồng bộ → 014 | 015 | 016
   → 018 truy xuất (019 lập kế hoạch, 020–023 truy xuất, 024 ghép bằng chứng, 025 chính sách)
Toàn bộ được vận hành qua 004 + 005.
```
