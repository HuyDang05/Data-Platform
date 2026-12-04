# Tài liệu tham khảo

Các bài báo cốt lõi mà thiết kế hệ thống dựa trên. Mỗi file PDF là bản công khai do tác giả
hoặc nhà xuất bản phát hành (arXiv, trang tác giả, VLDB, CIDR).

## Cách đọc phần tô vàng

- Trong mỗi PDF, các câu/đoạn được hệ thống **sử dụng, áp dụng hoặc trích dẫn** được tô vàng.
- Rê chuột (hoặc bấm) vào chỗ tô để xem **ghi chú**: hệ thống áp dụng ở module/file nào, với tham số gì,
  và ca kiểm thử nào chứng minh. Ghi chú có tác giả "Data Platform".
- Biểu tượng ghi chú ở **góc phải trang 1** tóm tắt toàn bộ cách hệ thống dùng bài báo đó.
- Mở bằng trình đọc PDF thông thường (Edge, Chrome, Adobe Acrobat, Foxit); xem danh sách ghi chú ở
  khung Comments/Annotations.

| # | Trang có tô vàng | Nội dung được tô |
| --- | --- | --- |
| 1 | 1, 4, 5, 6, 9 | cấu trúc đồ thị nhiều tầng, tham số `ef`, tiêu chí recall, cosine sau chuẩn hóa |
| 2 | 19, 26, 29, 30 | công thức IDF, hàm bão hòa, chuẩn hóa độ dài, công thức BM25, khoảng giá trị k1/b |
| 3 | 1 | định nghĩa RRF, công thức, hằng số k = 60 và lý do chọn |
| 4 | 1, 4 | chức năng dense retrieval, độ dài 8.192 token, đa ngôn ngữ, vector [CLS] chuẩn hóa, tích vô hướng |
| 5 | 1, 3, 4, 7 | trích nguồn (provenance), bộ nhớ phi tham số, chia đoạn, HNSW, cập nhật tri thức bằng đổi chỉ mục |
| 6 | 1, 3, 4, 6, 8 | độ phức tạp bậc hai, nguyên tắc blocking, khóa block, độ đo PC/PQ, Standard Blocking, giới hạn kích thước block |
| 7 | 2, 3 | các chiều completeness / consistency / tham chiếu, "unit test" khai báo, lỗi và cảnh báo, isComplete/isUnique |
| 8 | 1, 2 | lease theo thời gian, định nghĩa lease, lease ngắn, chờ lease hết hạn, tôn trọng lease sau sự cố |
| 9 | 2, 7, 10 | định danh và ngữ cảnh, property graph, Neo4j, truy vấn đường đi |
| 10 | 1, 3 | lý do kiến trúc, tính năng quản trị (giao dịch, phiên bản, audit, chỉ mục), lớp siêu dữ liệu quyết định phiên bản |

| # | File | Trích dẫn | Dùng ở đâu trong hệ thống |
| --- | --- | --- | --- |
| 1 | [01_Malkov2018_HNSW.pdf](01_Malkov2018_HNSW.pdf) | Y. A. Malkov, D. A. Yashunin. *Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs.* IEEE TPAMI 42(4), 2020 (arXiv:1603.09320, 2016). | Chỉ mục HNSW của pgvector ở L3-M02 (kho vector); tham số `ef_search`, đo recall@10 ở TC-PERF/HNSW. |
| 2 | [02_Robertson2009_BM25_and_Beyond.pdf](02_Robertson2009_BM25_and_Beyond.pdf) | S. Robertson, H. Zaragoza. *The Probabilistic Relevance Framework: BM25 and Beyond.* Foundations and Trends in Information Retrieval 3(4), 2009. | Truy xuất từ khóa (phương án A, BM25 + đồng nghĩa) ở L2-M07 và L4-M04. |
| 3 | [03_Cormack2009_Reciprocal_Rank_Fusion.pdf](03_Cormack2009_Reciprocal_Rank_Fusion.pdf) | G. V. Cormack, C. L. A. Clarke, S. Büttcher. *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods.* SIGIR 2009. | Truy xuất lai (phương án C, RRF với k = 60) ở L4-M04. |
| 4 | [04_Chen2024_BGE_M3_Embedding.pdf](04_Chen2024_BGE_M3_Embedding.pdf) | J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, Z. Liu. *M3-Embedding (BGE-M3): Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation.* Findings of ACL 2024 (arXiv:2402.03216). | Mô hình nhúng `bge-m3` (phương án B, vector dày đặc) ở L2-M07. |
| 5 | [05_Lewis2020_Retrieval_Augmented_Generation.pdf](05_Lewis2020_Retrieval_Augmented_Generation.pdf) | P. Lewis et al. *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020 (arXiv:2005.11401). | Định hướng Tầng 4: truy xuất có kiểm soát và gom bằng chứng (L4-M07) làm ngữ cảnh cho mô hình ngôn ngữ. |
| 6 | [06_Papadakis2020_Blocking_Filtering_Entity_Resolution_Survey.pdf](06_Papadakis2020_Blocking_Filtering_Entity_Resolution_Survey.pdf) | G. Papadakis, D. Skoutas, E. Thanos, T. Palpanas. *Blocking and Filtering Techniques for Entity Resolution: A Survey.* ACM Computing Surveys 53(2), 2020 (arXiv:1905.06167). | Liên kết thực thể L2-M05: sinh ứng viên bằng blocking nhiều lượt, chấm điểm theo đặc trưng, ngưỡng tự động/duyệt. |
| 7 | [07_Schelter2018_Automating_Data_Quality_Verification.pdf](07_Schelter2018_Automating_Data_Quality_Verification.pdf) | S. Schelter, D. Lange, P. Schmidt, M. Celikel, F. Biessmann, A. Grafberger. *Automating Large-Scale Data Quality Verification.* PVLDB 11(12), 2018. | Cổng chất lượng L2-M08: bộ luật kiểm tra khai báo (tính đầy đủ, hợp lệ, duy nhất) trước khi phát hành bản kê. |
| 8 | [08_Gray1989_Leases.pdf](08_Gray1989_Leases.pdf) | C. G. Gray, D. R. Cheriton. *Leases: An Efficient Fault-Tolerant Mechanism for Distributed File Cache Consistency.* SOSP 1989. | Hợp đồng thuê (lease) có thời hạn và fencing token của bước xử lý L2-M01, hàng duyệt L2-M08; phục hồi khi worker chết (TC-REL-001/008). |
| 9 | [09_Hogan2021_Knowledge_Graphs.pdf](09_Hogan2021_Knowledge_Graphs.pdf) | A. Hogan et al. *Knowledge Graphs.* ACM Computing Surveys 54(4), 2021 (arXiv:2003.02320). | Đồ thị tri thức Neo4j ở L3-M03 và truy xuất đồ thị L4-M05. |
| 10 | [10_Armbrust2021_Lakehouse.pdf](10_Armbrust2021_Lakehouse.pdf) | M. Armbrust, A. Ghodsi, R. Xin, M. Zaharia. *Lakehouse: A New Generation of Open Platforms that Unify Data Warehousing and Advanced Analytics.* CIDR 2021. | Kiến trúc nền tảng dữ liệu nhiều tầng: tách nguồn, xử lý, lưu trữ phục vụ và truy cập; bản kê có phiên bản và siêu dữ liệu/lineage (L3-M04). |
