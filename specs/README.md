# Tài liệu đặc tả theo module

> Cập nhật **2026-12-03** theo mã nguồn hiện tại (as-built). Khi tài liệu và mã nguồn khác nhau, mã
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
| [l1-m01](l1-m01-source-registry/spec.md) | L1-M01 Source Registry | Đăng ký nguồn, cấu hình có phiên bản, vault credential |
| [l1-m02](l1-m02-connector-adapters/spec.md) | L1-M02 Connector Adapters | Catalog connector, adapter MongoDB / Google Drive |
| [l1-m03](l1-m03-validation-discovery/spec.md) | L1-M03 Validation & Discovery | Kiểm tra, khám phá, duyệt, phát hành source manifest |
| [l2-m01](l2-m01-processing-workflow/spec.md) | L2-M01 Orchestrator | Run, DAG, cổng thủ công, phục hồi |
| [l2-m02](l2-m02-ingestion/spec.md) | L2-M02 Ingestion | Nạp bản ghi thành raw envelope |
| [l2-m03](l2-m03-document-extraction/spec.md) | L2-M03 Document Extraction | Trích xuất PDF / DOCX / TXT |
| [l2-m04](l2-m04-cleaning-normalization/spec.md) | L2-M04 Normalization | Làm sạch, chuẩn hóa, lineage |
| [l2-m05](l2-m05-entity-resolution/spec.md) | L2-M05 Entity Resolution | Thực thể chuẩn, liên kết chéo nguồn |
| [l2-m06](l2-m06-semantic-enrichment/spec.md) | L2-M06 Semantic Enrichment | Luật + Gemini tùy chọn |
| [l2-m07](l2-m07-chunking-embedding/spec.md) | L2-M07 Chunking & Embedding | BM25 và `bge-m3` |
| [l2-m08](l2-m08-quality-review/spec.md) | L2-M08 Quality & Publication | 18 luật chất lượng, review, manifest |
| [l3-m01](l3-m01-curated-store/spec.md) | L3-M01 Curated Store | Kho dữ liệu tuyển chọn |
| [l3-m02](l3-m02-vector-index/spec.md) | L3-M02 Vector Index | pgvector, tìm lexical/dense |
| [l3-m03](l3-m03-knowledge-graph/spec.md) | L3-M03 Knowledge Graph | Neo4j |
| [l3-m04](l3-m04-metadata-lineage/spec.md) | L3-M04 Metadata & Lineage | Catalog, receipt, head, lineage |
| [l4-m01](l4-m01-unified-access/spec.md) | L4-M01 Unified Access | API truy xuất tri thức |
| [l4-m02](l4-m02-retrieval-planner/spec.md) | L4-M02 Planner | Lập kế hoạch theo luật |
| [l4-m03](l4-m03-structured-retriever/spec.md) | L4-M03 Structured Retriever | Truy xuất có cấu trúc |
| [l4-m04](l4-m04-semantic-retriever/spec.md) | L4-M04 Semantic Retriever | Lexical / dense / hybrid (RRF) |
| [l4-m05](l4-m05-graph-retriever/spec.md) | L4-M05 Graph Retriever | Truy xuất đồ thị |
| [l4-m06](l4-m06-metadata-lineage-retriever/spec.md) | L4-M06 Lineage Retriever | Snapshot và lineage |
| [l4-m07](l4-m07-context-evidence-composer/spec.md) | L4-M07 Composer | Ghép bằng chứng, trích dẫn |
| [l4-m08](l4-m08-access-policy/spec.md) | L4-M08 Access Policy | Chính sách truy cập, che PII |
| [l5-m01](l5-m01-management-gateway/spec.md) | L5-M01 Management Gateway | API quản trị an toàn cho trình duyệt, đăng nhập và ma trận quyền theo vai |
| [l5-m02](l5-m02-management-web-app/spec.md) | L5 Control Plane (web app) | Đăng nhập + 31 màn hình vận hành, khóa theo vai |

## Luồng liên kết giữa các module

```text
L1  M01 đăng ký → M03 kiểm tra, khám phá, phát hành manifest (M02 adapter)
L2  M01 điều phối → M02 | M03 → M04 → M05 → M06 → M07 → M08 (manifest phát hành)
L3  M04 đồng bộ → M01 curated | M02 vector | M03 graph
L4  M01 truy xuất: M02 lập kế hoạch, M03–M06 truy xuất, M07 ghép bằng chứng, M08 chính sách
L5  M01 gateway + M02 web app vận hành toàn bộ
```
