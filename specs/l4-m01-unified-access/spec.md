# Đặc tả module: L4-M01 — Unified Access

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m01_unified_access`](../../src/data_platform/layer4_access/m01_unified_access) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M01 là **cửa vào duy nhất** của truy xuất tri thức: nhận câu hỏi có kiểm soát, điều phối vòng đời
(chính sách → snapshot → kế hoạch → truy xuất → ghép bằng chứng → kiểm sau → audit) và trả phản hồi
có quản trị. REST là transport duy nhất hiện thực.

## 2. Phạm vi

**Module thực hiện:**

- API `/api/knowledge/v1` (`GET /capabilities`, `POST /query`), được gateway Layer 5 bắc cầu.
- Điều phối thứ tự: identity → quota → PRE → heads → plan → retrieval → compose → POST → kiểm lại chính sách/head → audit → release.
- Chuẩn lỗi an toàn, cursor binding, metadata audit, công bố capability trung thực.

**Ngoài phạm vi:**

- Không sở hữu lưu trữ, migration, thuật toán truy xuất/xếp hạng hay cache.
- Không có transport nội bộ/MCP.

## 3. Kịch bản sử dụng

Trên **Knowledge Query** (`/catalog/query`): chọn purpose (`CUSTOMER_SUPPORT`), mode (`STRUCTURED`,
`GRAPH`, `HYBRID`…), loại và mã đối tượng, scope. Kết quả hiện trạng thái (`ANSWERED`/`PARTIAL`),
quyết định chính sách, snapshot đã ràng buộc, kết quả đã che PII, bằng chứng và trích dẫn.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Bộ mode: `STRUCTURED`, `LEXICAL`, `DENSE`, `HYBRID`, `GRAPH`, `LINEAGE`; purpose: `ANALYTICS`, `COMPLAINT_HANDLING`, `CUSTOMER_SUPPORT`.
- **FR-02** — Từ chối thì **không** gọi head hay retrieval.
- **FR-03** — Chỉ trả khi có xác nhận audit và chính sách/head còn hiệu lực.
- **FR-04** — Danh tính REST (tổ chức, vai) do cấu hình server quyết định, không lấy từ trình duyệt.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Deadline mỗi truy vấn (`…_DEADLINE_SECONDS`, ví dụ 30 s).
- **NFR-02** — Chỉ một lần retry toàn yêu cầu.
- **NFR-03** — Log không chứa nội dung, câu hỏi nhạy cảm hay PII.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | `POST /api/knowledge/v1/query` (bearer token) |
| Ra | `GovernedKnowledgeResponseV1`; audit an toàn (JSONL `layer4_audit_journal_file`) |

## 7. Hạn chế hiện tại

- Nhật ký audit chỉ append, không chống giả mạo.
- Chỉ REST.
- Xác thực bằng token cục bộ: mọi người gọi hợp lệ nhận cùng vai và tổ chức cấu hình (`UnifiedAccessPrincipalMiddleware`); chưa có đăng nhập theo người dùng.
