# Chạy kiểm thử Data Platform

Trạng thái và phần chưa hoàn tất: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

Bộ chạy chung: `tests/run_all.py`. Yêu cầu và phạm vi gốc: [TEST_PLAN.md](TEST_PLAN.md).
Các tệp test cũ giữ nguyên cây module; frontend vẫn nằm cạnh màn hình.

## Chuẩn bị một lần

Mở PowerShell tại thư mục gốc dự án. Dùng Python/uv theo `.python-version` và `pyproject.toml`, Node thuộc dải `engines` trong package.json.

```powershell
uv sync --frozen --group report
npm.cmd --prefix frontend/management-web-app ci
```

Làn L2 cần Docker Desktop đang chạy ở chế độ Linux containers. Runner tự tạo PostgreSQL 17 + pgvector, Redis 7, Neo4j 5 và MongoDB 7; chỉ mở cổng trên 127.0.0.1. Mỗi phiên có project, cổng, mật khẩu và volume riêng. Dừng hoặc khởi động lại dịch vụ vẫn giữ dữ liệu trong phiên; kết thúc phiên xóa container và volume.

Không cần cấu hình .env để chạy test. Runner không đọc .env hay .secrets và xóa các biến kết nối phát triển khỏi môi trường con. L2 chỉ dùng các dịch vụ do chính phiên test tạo. Không dùng lệnh docker compose down chung cho môi trường phát triển.

## Các lệnh thường dùng

Chạy toàn bộ L0, L1, L2:

```powershell
uv run python tests/run_all.py
```

Chạy backend không cần dịch vụ, giao diện và khả năng tiếp cận:

```powershell
uv run python tests/run_all.py --lanes L1
```

Chạy riêng tĩnh hoặc tích hợp:

```powershell
uv run python tests/run_all.py --lanes L0
uv run python tests/run_all.py --lanes L2
```

Kiểm tra tính ổn định L1 ba lần liên tiếp:

```powershell
uv run python tests/run_all.py --lanes L1 --repeat 3
```

Lưu mốc kiểm thử:

```powershell
uv run python tests/run_all.py --lanes L0,L1,L2 --baseline
```

L0 có quét lỗ hổng qua mạng. L1 mặc định dùng hai worker xdist; `--workers 1` chạy tuần tự. L2 chạy tuần tự để các ca tiêm lỗi không ảnh hưởng ca chạy song song. Phép đo tải đầy đủ gồm 5 mức đồng thời × 60 s × 3 lần, nên riêng phép đo này mất ít nhất 15 phút. Thời gian khởi tạo hoặc tải ảnh Docker phụ thuộc máy.

## Xem báo cáo

Sau mỗi lượt chạy, đường dẫn báo cáo được in trên terminal và lưu tại `tests/reports/LATEST.txt`.

```powershell
$report = Get-Content tests/reports/LATEST.txt
Start-Process -FilePath (Join-Path $report "TEST_REPORT.html")
```

Trong thư mục `tests/reports/<thời-điểm>_<commit>/`:

| Tệp hoặc thư mục | Nội dung |
|---|---|
| TEST_REPORT.html | Báo cáo tổng hợp mở bằng trình duyệt |
| TEST_REPORT.md | Bản Markdown cùng nội dung |
| results.json | Từng kết quả đã chuẩn hóa, mã ca và yêu cầu |
| junit/ | JUnit XML của pytest, Vitest, axe |
| coverage/combined/html/index.html | Độ phủ Python gộp các làn đã chạy |
| coverage/l1/frontend/index.html | Độ phủ frontend; khi lặp, thay l1 bằng l1-1, l1-2, l1-3 |
| metrics/ | CSV số đo thô, số đo tổng hợp; JSON audit và sai khác OpenAPI |
| environment.json | Commit, thay đổi chưa commit, máy, phiên bản và checksum |
| defects.csv | Lỗi cần xem xét; không tự sửa mã sản phẩm |
| inventory.csv | Kiểm kê hàm test và liên kết yêu cầu |
| implementation_gaps.csv | Điều kiện trong kế hoạch chưa có bằng chứng thực thi |
| cleanup_log.csv | Quyết định giữ hoặc dọn test cũ |
| logs/ | Lệnh và log từng công cụ, hữu ích khi một bước không khởi động được |
| latex/ | Bảng xuất cho Chương 4; bảng thiếu số đo ghi BLOCKED |
| figures/ | PDF vector; chỉ vẽ các phép đo thực sự có dữ liệu |

Mã thoát: **0** không có lỗi/chặn trong phạm vi đánh giá; **1** có FAIL; **2** còn BLOCKED.
PASS của một test chỉ xác nhận assertion đã chạy. Liên kết một tệp với mã ca không có nghĩa mọi nhánh trong điều kiện kế hoạch đã được phủ. Ma trận vai trò phân biệt kiểm tra hàm xác thực quyền với kiểm tra HTTP trên tài nguyên thực.

Coverage của một làn chỉ là một phần mã. Runner gộp dữ liệu coverage trước khi áp dụng cổng toàn dự án: giữ nguyên ngưỡng tổng hợp 85% của cấu hình hiện có, đồng thời kiểm tra dòng ≥85%, nhánh ≥70%. Chạy riêng L1 không đủ bằng chứng cho cổng coverage toàn hệ thống; không được kết luận đã đạt nghiệm thu từ một làn.


Coverage backend hiện thu từ tiến trình pytest; các tiến trình API/worker riêng do fixture khởi tạo chưa được gom coverage tự động. Vì vậy báo cáo phân biệt ca hệ thống đã thực thi với dòng mã có số liệu coverage, và vẫn giữ nguyên các ngưỡng kiểm tra độ phủ.

## Dữ liệu vàng và L3

Xem [data/README.md](data/README.md), mẫu trong `data/templates/`, checksum trong `data/MANIFEST.json`.
Chưa có DS-03 mở rộng, DS-04, DS-05 thì các phép đo tương ứng phải BLOCKED. Dữ liệu tự sinh không thay thế nhãn thật.

L3 hiện đánh giá truy xuất chỉ đọc qua API đã được chủ dự án chuẩn bị; không reset, không chạy đồng bộ ghi hoặc sửa dữ liệu nguồn:

```powershell
$env:DP_TEST_ENABLE_REAL_LANE = "1"
$env:DP_TEST_ACCEPTANCE_URL = "http://127.0.0.1:8000"
uv run python tests/run_all.py --lanes L3
```

Chỉ chạy lệnh này sau khi có nhãn đã duyệt, checksum đúng và ngăn xếp phát triển đã sẵn sàng. DS-05 cần `requests_by_mode` A/B/C với request đầy đủ theo hợp đồng KnowledgeQueryV1, đúng tổ chức, scope và snapshot; `relevant_ids` dùng result_id trả qua Tầng 4. Runner cấp lại request_id, correlation_id và deadline cho từng lần gọi.

## Những sai khác đã xác minh

- M08 hiện có QR-001–QR-016; kế hoạch ghi 18 luật. Không giả lập hai luật chưa có.
- 17 tệp hiệu năng cũ thực tế có các assertion hữu ích; giữ lại thay vì xóa theo nhận định trong kế hoạch.
- SYS-001 cần hai nguồn để mở M05. M07 chỉ chia đoạn tài liệu, nên luồng MongoDB mở M05, M06, M08 theo mã.
- Parser MongoDB quản trị hiện tạo kết nối SRV/TLS. Fixture API chỉ thay ranh giới tạo MongoClient bằng kết nối tới MongoDB disposable; truy vấn dữ liệu vẫn chạy trên MongoDB thật. SRV/TLS được kiểm tra riêng trong test adapter.
- Phép đo API dùng ngăn xếp dùng một lần và dữ liệu tổng hợp, không đại diện tải sản xuất.
- Các trường hợp chưa được hiện thực hoặc chưa có đủ dữ liệu được liệt kê rõ trong implementation_gaps.csv; báo cáo không chứng nhận toàn bộ kế hoạch đã hoàn thành.


- SYS-002/SYS-005 dùng thư mục Google Drive giả lập tại ranh giới client metadata và tải byte; parser PDF/DOCX/TXT, API, worker, PostgreSQL/pgvector và Neo4j vẫn chạy thật trong fixture. Không kiểm tra OAuth hay khả năng kết nối Google Drive thật. Lịch phân giải nguồn trong fixture được rút từ 300 s xuống 5 s để kiểm tra hội tụ; hành vi phân giải giữ nguyên.
- ARC-002 đối chiếu đúng danh sách điểm lắp ghép hẹp trong kế hoạch. Các `composition.py` hiện có sẽ tạo sai khác cần rà soát tài liệu kiến trúc; kết quả này chưa đồng nghĩa hệ thống vi phạm thiết kế đã được phê duyệt.
- HNSW đo executor sản phẩm trên dữ liệu tổng hợp, ghi riêng `physical_index_use=NOT_VERIFIED`; chưa xác nhận execution plan đã chọn chỉ mục HNSW và không dùng số này để chứng nhận chất lượng ngữ nghĩa.

## Chạy lại một nhóm lỗi

Lọc backend bằng biểu thức pytest -k, vẫn giữ hạ tầng dùng một lần và báo cáo:

```powershell
uv run python tests/run_all.py --lanes L2 --l2-groups system --match test_mongo_sources
uv run python tests/run_all.py --lanes L2 --l2-groups core --match test_real_pgvector_exact
```

## Khi Docker bị gián đoạn

Nếu báo cáo có `L2-disposable-infrastructure` BLOCKED hoặc `L2-cleanup` FAIL, mở lại Docker Desktop và chờ engine sẵn sàng, rồi chạy lại nhóm L2 cần kiểm tra. Có thể liệt kê project test còn lại bằng `uv run python tests/cleanup.py`. Chỉ dọn một tên được liệt kê bằng `uv run python tests/cleanup.py --project <tên-project>`; tiện ích xác minh nhãn Compose và từ chối project không thuộc bộ test. Không dùng `docker system prune` hoặc dừng toàn bộ project phát triển.
