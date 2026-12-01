# Đặc tả module: L2-M01 — Processing Workflow Orchestrator

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer2_processing/m01_processing_workflow`](../../src/data_platform/layer2_processing/m01_processing_workflow) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Vai trò trong hệ thống

L2-M01 là **bộ điều phối** của toàn Layer 2. Nó biến một source manifest đã phát hành thành một
processing run bền vững, xây đồ thị bước (DAG) bất biến cho từng tài sản và điều khiển M02–M08 chạy
đúng thứ tự, có thể phục hồi. M01 không đọc nội dung nghiệp vụ và không cài đặt thuật toán nào của
M02–M08.

## 2. Phạm vi

**Module thực hiện:**

- Nhận manifest (khử trùng lặp bằng inbox) và tạo run.
- Dựng snapshot DAG bất biến theo `data_kind` của từng tài sản.
- Quản lý máy trạng thái run/step, cổng thủ công, lease, retry, phục hồi.
- Điều khiển run: PAUSE, RESUME, CANCEL, REPLAY, xóa cả dòng đời xử lý.
- Mở các giai đoạn M05–M08 và áp kết quả M08 vào run.

**Ngoài phạm vi:**

- Không đọc bản ghi/nội dung file; hợp đồng chỉ mang định danh, tham chiếu chính xác và metadata an toàn.
- Không quyết định chất lượng hay phát hành (M08).

## 3. Kịch bản sử dụng

1. Layer 1 phát hành manifest → M01 tạo run, tự chạy `:read` (M02 hoặc M03) và `:normalize` (M04).
2. Run dừng sau M04. Trên **Stage Orchestration**, người vận hành mở lần lượt M05 (ít nhất 2 nguồn),
   M06, M07, M08.
3. Một bước lỗi: người vận hành Retry (REPLAY dùng lại hiệu ứng đã commit) hoặc Restart từ đầu.

## 4. Yêu cầu chức năng (đã hiện thực)

- **FR-01** — Một `EventEnvelopeV1`/`SourceManifestV1` tạo đúng một run; sự kiện trùng bị hấp thụ.
- **FR-02** — Mỗi tài sản có chuỗi nút `:read → :normalize → :entities → :semantics → :embedding` và nút run-level `run:quality`.
- **FR-03** — Chế độ kích hoạt nút: `ALWAYS`, `CONDITIONAL`, `MANUAL`, `DISABLED`.
- **FR-04** — Chính sách phát triển `thesis-m01-m08-v1`: M06/M07/M08 thủ công, M07 chỉ cho tài liệu, hoàn tất bằng `FINAL_PUBLISH`.
- **FR-05** — M05 yêu cầu cohort ≥ 2 nguồn đã xong M04 (`L2-M05-MULTI-SOURCE-REQUIRED`).
- **FR-06** — M06/M07/M08 mở bằng REPLAY trên snapshot kế tiếp, tái sử dụng mọi hiệu ứng trước đó; chạy lại một giai đoạn làm vô hiệu các giai đoạn sau.
- **FR-07** — Lệnh bước mang tối đa 64 artifact; M08 nhận một digest `RUN_OUTPUT_SET`.
- **FR-08** — Tối đa 3 lần thử cho mỗi bước.

## 5. Yêu cầu phi chức năng và bất biến

- **NFR-01** — Snapshot và manifest bất biến; run cũ được giữ lại để audit.
- **NFR-02** — Lease: lệnh chờ trong hàng đợi tối đa bằng visibility window (4 giờ); khi `RUNNING` có lease 15 phút gia hạn bằng heartbeat.
- **NFR-03** — Fencing (generation) ngăn worker cũ ghi đè kết quả của lần thử mới.
- **NFR-04** — Khởi động lại worker không mất trạng thái; scheduler thu hồi lease hết hạn.

## 6. Đầu vào, đầu ra

| Hướng | Nội dung |
| --- | --- |
| Vào | `layer1.source-manifest.published.v1`; `ProcessingStepStatusV1/V2` từ module sở hữu; lệnh mở giai đoạn/điều khiển |
| Ra | `ProcessingStepCommandV1/V2` qua Celery; `ProcessingRunStatusV1` cho console |

## 7. Hạn chế hiện tại

- Console chưa mở thao tác PAUSE/RESUME (module có hỗ trợ).
- Chính sách workflow được chọn khi composition khởi động, chưa chỉnh trên giao diện.
