# Đặc tả module: L4-M02 — Retrieval Planner & Router

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer4_access/m02_retrieval_planner`](../../src/data_platform/layer4_access/m02_retrieval_planner) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L4-M02 **lập kế hoạch tất định**: từ ngữ cảnh đã được cấp quyền và snapshot, sinh ra một DAG truy
xuất hữu hạn hoặc một quyết định “không có kế hoạch” có kiểu.

## 2. Phạm vi

**Module thực hiện:**

- Kiểm tra ngữ cảnh quyền và snapshot, giao bộ lọc của client.
- Kiểm capability/profile đã công bố.
- Trả DAG hoặc non-plan.
- Câu hỏi tiếng Việt được đọc bởi `wiring/understanding.py` (luật, không mô hình, không mạng): intent `ENTITY`/`RELATIONSHIP`/`PROVENANCE`/`TEXT` và tối đa một định danh.

**Ngoài phạm vi:**

- Không truy xuất, không mở kho, không lưu, không HTTP/worker.
- Không dùng LLM.

## 3. Kịch bản sử dụng

“đơn hàng của khách QH-CUST-000026” → intent quan hệ, định danh mã khách → bước graph. Câu hỏi không định danh → truy xuất văn bản.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Định danh nhận diện: `ent_…`, mã nghiệp vụ, email, điện thoại, tên người sau từ gợi ý hoặc trong ngoặc kép.
- **FR-02** — Khớp từ gợi ý trên văn bản bỏ dấu.
- **FR-03** — `query_mode` tường minh thắng từ gợi ý.
- **FR-04** — Một câu hỏi một intent: ưu tiên quan hệ → nguồn gốc → thông tin thực thể.
- **FR-05** — Thiếu capability trả quyết định có kiểu, không thay bằng mode yếu hơn; PINNED không rơi về CURRENT.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Tất định và nhanh (không mạng).
- **NFR-02** — Hợp đồng đóng, DAG hữu hạn.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | Ngữ cảnh quyền, snapshot, yêu cầu đã chuẩn hóa |
| Ra | `RetrievalPlanV1` hoặc non-plan |

## 7. Hạn chế hiện tại

- Hiểu câu hỏi theo luật, không bao phủ mọi cách diễn đạt.
- Một intent mỗi câu.
