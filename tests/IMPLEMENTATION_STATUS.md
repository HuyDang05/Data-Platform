# Trạng thái triển khai bộ kiểm thử — 01/12/2026

Bộ test hiện tại **chưa hoàn tất toàn bộ kế hoạch**. Có 101/123 điều kiện có một phần bằng chứng thực thi; điều này chỉ xác nhận các assertion đã chạy, không chứng minh mọi nhánh của 101 điều kiện đều được phủ. Có 22 điều kiện chưa có bằng chứng, gồm hai ca trình duyệt tùy chọn.

Đã có bộ chạy L0/L1/L2, L3 truy xuất có điều kiện, hạ tầng disposable, ánh xạ mã ca/yêu cầu, báo cáo HTML/Markdown/CSV/JUnit/coverage/LaTeX/PDF, phép đo tải và HNSW, tiêm lỗi PostgreSQL/Redis, luồng MongoDB/tài liệu và các mẫu dữ liệu vàng.

## Phần còn thiếu

| Nhóm | Mã ca chưa có bằng chứng | Việc cần tiếp tục |
| --- | --- | --- |
| L3 | TC-L3-010, TC-L3-011 | Kiểm tra dựng lại đồ thị sau mất dữ liệu và kiểm tra không lưu dữ liệu thô |
| Hệ thống | TC-SYS-003, TC-SYS-004, TC-SYS-006 | Liên kết giữa hai nguồn qua đồ thị; duyệt → bản kê v2 → CURRENT/PINNED; tái lập toàn luồng |
| Phục hồi | TC-REL-001, TC-REL-006, TC-REL-007, TC-REL-008 | Kill worker; mất kick L3; Neo4j ngừng; khởi động lại API/worker giữa lần chạy |
| Hiệu năng | TC-PERF-004, TC-PERF-005, TC-PERF-006, TC-PERF-007 | Thông lượng từng bước, 1/2/4 worker, độ trễ hàng đợi, thời gian vật chất hóa từng module |
| Chất lượng | TC-QUAL-001, TC-QUAL-002, TC-QUAL-005, TC-QUAL-006, TC-QUAL-007 | Hoàn thiện evaluator DS-03/DS-04, đối soát số lượng, lỗi cố ý M08, truy xuất biến hình; một phần cần nhãn thật |
| Chờ DS-05 | TC-PERF-003, TC-QUAL-003 | Ca truy xuất A/B/C đã viết; cần dữ liệu vàng được duyệt và snapshot ghim |
| Tùy chọn | TC-UI-003, TC-UI-004 | E2E trình duyệt bằng Playwright chưa triển khai |

Các điều kiện thiếu không được thay bằng số liệu tổng hợp hay đánh dấu PASS. Các guard kiểm tra nhãn DS-03/DS-04/DS-05 không thay thế evaluator đo chất lượng.

## Xem bằng chứng

Báo cáo tổng hợp: `tests/reports/20261201-validated-v2_16cee10/TEST_REPORT.html`.

Trong thư mục báo cáo:

- `implementation_gaps.csv`: phân biệt chưa có ca được gắn mã và đã có ca nhưng chưa thực thi.
- `metrics/condition_status.csv`: trạng thái của đủ 123 điều kiện.
- `provenance.json` và `evidence/`: lượt chạy nguồn, quy tắc chọn và checksum JSON thô.
- `defects.csv`: sai khác cần xử lý; không phải mọi phát hiện scanner đều là lỗ hổng đã xác nhận.

Cách chạy và xem báo cáo mới: [README.md](README.md). Mẫu và cách gán nhãn: [data/README.md](data/README.md).
