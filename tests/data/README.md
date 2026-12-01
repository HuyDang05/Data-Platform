# Dữ liệu vàng và hướng dẫn gán nhãn

DS-01/DS-02 do tests/support/datagen sinh ra là dữ liệu giả để kiểm thử chức năng, không dùng làm số liệu chất lượng trên dữ liệu thật.

## DS-03: liên kết thực thể

Tạo entity-resolution-gold-v2.json theo templates/entity-resolution.example.json. Lấy ít nhất 200 cặp ngẫu nhiên phân tầng theo loại thực thể và mức điểm ứng viên M05; lưu seed, nguồn lấy mẫu, phiên bản chính sách và người gán nhãn. Cố gắng cân bằng cặp khớp/không khớp. Hai bản ghi khớp khi có bằng chứng cùng một thực thể thực tế, không chỉ tên giống. Trường hợp thiếu bằng chứng đánh dấu uncertain để người thứ hai phân xử, không đưa vào tính điểm trước khi xử lý. Không để cùng một cụm thực thể xuất hiện cả calibration và held_out. Đóng băng chính sách trước khi mở held_out.

Mẫu chỉ mô tả định dạng; không chứa nhãn thay cho chủ dự án.

## DS-04: làm giàu

Tạo semantic-enrichment-gold-v1.json theo mẫu, ít nhất 30 tài liệu và 30 bản ghi. Mỗi nhãn có subject, predicate, object, nguồn và evidence offsets (hoặc vị trí trang khi có). Định nghĩa rõ loại quan hệ và giá trị; hai người phân xử trường hợp mơ hồ. Tách đánh giá RULE_ONLY và MODEL_ASSIST. Không chấp nhận nhãn không có bằng chứng.

## DS-05: truy xuất

Tạo retrieval-gold-v1.json gồm ít nhất 26 câu hỏi, khuyến nghị 50. Mỗi câu có query_id, query, relevant_ids là định danh đoạn đã vật chất hóa thực sự. Cố định snapshot, corpus checksum và model profile trước đánh giá. Không gán relevant từ thứ hạng hệ thống rồi dùng lại để chứng minh chất lượng.

## Đóng băng dữ liệu

Sau khi duyệt nhãn, đặt tệp trong tests/data/, cập nhật đường dẫn và SHA-256 trong MANIFEST.json bằng:
```powershell
Get-FileHash tests/data/retrieval-gold-v1.json -Algorithm SHA256
```
Không tự cập nhật checksum mỗi lần chạy. Nếu checksum lệch, runner dừng và ghi BLOCKED.
Không đưa dữ liệu cá nhân hoặc bí mật thật vào Git. Lưu phiên bản đã ẩn danh nhưng giữ định danh truy vết.

## Quy trình gán nhãn thực tế

1. Sao chép tệp `*.example.json` tương ứng sang tên tệp đích ở trên. Giữ `approved: false` trong khi làm nhãn.
2. DS-03: chia **thực thể** vào calibration hoặc held_out trước khi lấy cặp. Chỉ ghép cặp trong cùng một phần; không để một thực thể hay bản ghi xuất hiện ở cả hai phần. Điền `left_cluster_id` và `right_cluster_id` cho cả cặp không khớp. `match=true` khi hai mã này giống nhau, `false` khi khác nhau. Mã thực thể phải phản ánh bằng chứng đã phân xử, không lấy từ quyết định của M05.
3. Với từng cặp, điền `left_id`, `right_id`, phần dữ liệu, bằng chứng và người gán nhãn. Cặp chưa đủ bằng chứng để kết luận để ở tệp làm việc riêng; không ép thành nhãn âm và không đưa vào tập được duyệt.
4. DS-04: hoàn thành riêng danh sách 30 tài liệu và 30 bản ghi. Với mỗi quan hệ đúng, ghi định danh nguồn/phiên bản, chủ thể, loại quan hệ, giá trị đích và đoạn bằng chứng có vị trí. Giữ cả ví dụ không có quan hệ để phát hiện báo nhầm. Thống nhất danh mục loại quan hệ trước khi gán nhãn.
5. DS-05: đặt câu hỏi trước khi xem thứ hạng. Đối chiếu độc lập các đoạn trong corpus đóng băng rồi điền toàn bộ `relevant_ids` đúng. Sao chép request A/B/C từ mẫu, thay mọi giá trị `FILL_*`, giữ cùng tổ chức/phạm vi/bản kê/phiên bản/checksum ở cả ba chế độ. `text_query` phải đúng câu hỏi; dùng `PINNED` để tập đánh giá không đổi khi con trỏ CURRENT tiến. Runner cấp request_id, correlation_id và deadline mỗi lần gọi.
6. Nhờ người thứ hai phân xử nhãn mơ hồ; ghi người duyệt và phiên bản chính sách đã đóng băng. Chỉ khi hoàn thành mới đổi `approved` thành `true`, tính SHA-256 và cập nhật đúng mục trong MANIFEST.json.
7. Kiểm tra cấu trúc nhãn bằng `uv run pytest tests/quality/test_gold_inputs.py --dp-lane L1 --no-cov`. Đây là kiểm tra dữ liệu đầu vào; kết quả PASS của lệnh này chưa phải điểm chất lượng của hệ thống. L3 hiện triển khai phép đo truy xuất DS-05; các phép đo DS-03/DS-04 còn thiếu phải được theo dõi trong báo cáo khoảng trống.

Không sửa nhãn, chính sách hoặc corpus để cải thiện điểm sau khi đã xem held_out. Nếu cần thay đổi, tạo phiên bản mới và ghi rõ lý do.
