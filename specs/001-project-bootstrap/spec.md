# Feature Specification: F000 — Project Bootstrap & Development Foundation

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F000`

**Feature Directory**: `specs/001-project-bootstrap`

**Created**: 2026-09-09

**Status**: Draft — đã kiểm tra chất lượng đặc tả, sẵn sàng lập plan

**Input**: User description: "Tạo nền tảng dự án chạy, kiểm thử và mở rộng được cho cả
5 layer; đọc chi tiết SRS/SDS Layer 1 và playbook phát triển; chỉ đặc tả F000."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

F000 cung cấp môi trường và quy trình phát triển cho dự án “Ứng dụng thiết kế Multi-Agent
vào việc trích xuất và làm giàu dữ liệu doanh nghiệp”. Người sử dụng chính là Developer;
Maintainer/Reviewer kiểm tra hành vi, độ an toàn và khả năng mở rộng. Giá trị bàn giao là
một luồng bootstrap → health → migration → background smoke → quality gate → restart
có thể kiểm chứng. Đây là nền chung của toàn platform; Layer 1 là layer đầu tiên sẽ sử dụng.

`001` là số thứ tự thư mục theo cấu hình Spec Kit; không thay đổi mã nghiệp vụ `F000`.
F001 là feature tiếp theo, không phải tên khác của thư mục này.

## User Scenarios & Testing *(mandatory)*

AC-001–AC-014 giữ ý nghĩa và mã từ prompt. AC-015 trở đi bổ sung hành vi cần thiết để kiểm
tra đầy đủ F000. Mã đầy đủ khi truy vết xuyên feature có dạng `F000/AC-001`.

### User Story 1 - Khởi động dự án từ clean checkout (Priority: P1)

**ID**: US1

Là Developer mới, tôi muốn làm theo hướng dẫn từ một bản clone sạch để có đủ môi trường
phát triển, không cần cấu hình từng service bằng kiến thức truyền miệng.

**Why this priority**: Đây là điều kiện bắt đầu phát triển và tái lập kết quả trên máy khác.

**Independent Test**: Dùng một checkout và tài nguyên local mới, thực hiện quy trình bootstrap
đã công bố; không cần chức năng đăng ký nguồn, discovery hoặc những user story nghiệp vụ.

**Acceptance Scenarios**:

1. **AC-001 — Bootstrap từ clean checkout. Given** máy đáp ứng prerequisite đã tài liệu
   hóa, repository sạch và chưa có tài nguyên của dự án, **When** Developer chuẩn bị cấu
   hình local theo mẫu rồi bootstrap, **Then** dependency được cài từ phiên bản đã khóa,
   API, worker, operational database, broker và database CRM demo được khởi tạo; không
   phải tạo database/queue hoặc sửa container thủ công, không cần credential SaaS.
2. **AC-023 — Prerequisite hoặc port không hợp lệ. Given** thiếu prerequisite đã công bố
   hoặc port dự kiến đã bị chiếm, **When** bootstrap, **Then** bước lỗi và cách khắc phục
   hiện rõ, không báo bootstrap thành công và không tự dừng ứng dụng khác trên máy.
3. **AC-013 — Restart. Given** core environment từng chạy thành công và còn dữ liệu local,
   **When** dừng rồi khởi động lại theo hướng dẫn, kể cả chạy lại bootstrap trên cùng
   revision, **Then** core hoạt động trở lại, revision được giữ đúng, tài nguyên không bị
   nhân đôi và không phải sửa database hoặc xóa volume thủ công.

### User Story 2 - Kiểm tra trạng thái ứng dụng (Priority: P1)

**ID**: US2

Là Developer, tôi muốn xem trạng thái API và dependency đang được kiểm tra để biết có
thể tiếp tục thao tác hay phải xử lý lỗi môi trường.

**Why this priority**: Một tiến trình còn chạy không đủ chứng minh môi trường sẵn sàng.

**Independent Test**: Khởi động API cùng database/broker kiểm thử; lần lượt làm gián đoạn
mỗi dependency và đối chiếu health, không cần worker hoàn thành smoke task.

**Acceptance Scenarios**:

1. **AC-002 — Health thành công. Given** API, operational database và broker hoạt động,
   migration tương thích, **When** đọc health, **Then** response đúng contract, có trạng
   thái healthy, application name, application/build version, trạng thái từng dependency,
   thời điểm quan sát và correlation identifier. Phạm vi health được nêu rõ.
2. **AC-003 — Dependency bị lỗi. Given** API đang chạy nhưng operational database hoặc
   broker không khả dụng, **When** đọc health, **Then** phản ánh degraded/unhealthy,
   chỉ rõ dependency lỗi bằng thông tin đã redact và không trả healthy. Khi dependency
   phục hồi, lần kiểm tra mới phản ánh trạng thái thực tế. Không suy ra worker đã xử lý
   được việc chỉ từ kết quả health; khả năng đó được xác minh qua US4.
3. **AC-016 — Error và correlation thống nhất. Given** một yêu cầu nền hợp lệ có correlation
   context, một yêu cầu thiếu context và một yêu cầu cố ý sai, **When** gửi chúng tới ứng
   dụng, **Then** context hợp lệ được tiếp nối hoặc context mới được tạo; lỗi trả envelope
   chung với code, message an toàn, khả năng retry và context để tìm đúng log. Log ghi
   operation, state/status, duration và error code khi lỗi; không lộ stack trace chứa secret.

### User Story 3 - Quản lý database schema bằng migration (Priority: P1)

**ID**: US3

Là Developer, tôi muốn khởi tạo và kiểm tra revision bằng quy trình migration đã công bố
để các môi trường có schema nhất quán.

**Why this priority**: Migration là nền của mọi thay đổi persistence sau F000.

**Independent Test**: Chỉ cần operational database trống hoặc có revision kiểm thử; không cần
broker, worker, CRM schema hoặc domain table của F001.

**Acceptance Scenarios**:

1. **AC-004 — Migration trên database trống. Given** operational database chưa có schema
   ứng dụng, **When** chạy migration đến revision được ứng dụng hỗ trợ, **Then** baseline
   được áp dụng thành công, revision hiện tại được truy vấn và đối chiếu được với revision
   mong đợi; không sinh domain table của Source Registry, asset hoặc discovery.
2. **AC-005 — Migration chạy lại. Given** database đã ở revision mới nhất được hỗ trợ,
   **When** chạy lại upgrade, **Then** thành công, giữ nguyên revision và không tạo schema
   hoặc dữ liệu trùng. Khi nhiều tiến trình cùng yêu cầu áp dụng baseline trên database
   trống, chỉ một lần áp dụng có hiệu lực; các tiến trình còn lại chờ hoặc nhận lỗi có
   kiểm soát, không cạnh tranh ghi revision hay tạo schema trùng.
3. **AC-017 — Migration lỗi hoặc revision không tương thích. Given** migration bị lỗi,
   database dùng revision khác revision ứng dụng hỗ trợ, hoặc volume cũ thuộc revision
   khác, **When** chạy migration/kiểm tra readiness, **Then** lỗi và revision liên quan được
   xác định, không ghi nhận hoàn tất giả; thao tác phụ thuộc schema không được chạy như
   bình thường cho đến khi khôi phục bằng quy trình được tài liệu hóa. Không tự reset
   database hoặc xóa dữ liệu để che lỗi.

### User Story 4 - Xác minh background worker (Priority: P1)

**ID**: US4

Là Developer, tôi muốn gửi smoke task qua ứng dụng và quan sát kết quả để chứng minh
ứng dụng, broker và worker phối hợp được.

**Why this priority**: Luồng này xác minh nền xử lý bất đồng bộ trước các tác vụ dữ liệu dài.

**Independent Test**: Gửi payload kiểm thử tổng hợp qua core environment, kiểm tra trạng thái,
kết quả định trước và log; không cần source connector hoặc business data.

**Acceptance Scenarios**:

1. **AC-006 — Worker smoke task. Given** core dependency và worker đang sẵn sàng,
   **When** gửi smoke task hợp lệ, **Then** ứng dụng xác nhận tiếp nhận với task/run ID
   trước khi công việc kết thúc, worker xử lý ngoài HTTP request và trả đúng kết quả
   định trước trong thời hạn đã cấu hình; trạng thái cùng correlation context quan sát được.
2. **AC-007 — Worker không hoạt động. Given** broker hoạt động nhưng worker dừng,
   **When** gửi smoke task, **Then** task có ID và trạng thái chờ quan sát được, không báo
   thành công; khi hết thời hạn chờ được công bố, việc quan sát kết quả phải thể hiện
   timeout. Nếu worker hoạt động lại trước hạn, task có thể tiếp tục theo policy đã công bố.
3. **AC-018 — Idempotent submit. Given** cùng environment, actor/tenant context và
   idempotency key trong thời gian lưu kết quả đã công bố, **When** gửi lặp hoặc gửi đồng
   thời cùng payload, kể cả sau restart API/worker thông thường, **Then** nhận lại cùng
   logical task và chỉ một kết quả có hiệu lực. Cùng key nhưng payload khác bị từ chối
   bằng lỗi conflict. Retry do transport không được làm phát sinh kết quả mới.
4. **AC-019 — Worker dừng giữa chừng. Given** smoke task đã bắt đầu,
   **When** worker bị ngắt rồi được khởi động lại, **Then** task cũ vẫn truy vết được và
   hoặc tiếp tục/retry trong budget hữu hạn, hoặc kết thúc failed/timed out với lý do rõ.
   Không mất dấu task, không báo success nếu chưa có kết quả hợp lệ, và callback muộn
   không được đổi terminal state đã công bố thành success.
5. **AC-025 — Budget hữu hạn. Given** dependency chưa sẵn sàng, task vượt thời hạn
   hoặc budget cấu hình không hợp lệ, **When** khởi động/gửi/quan sát task,
   **Then** mỗi bước dừng trong budget hợp lệ với trạng thái và lỗi rõ; budget thiếu,
   không dương hoặc không hữu hạn bị từ chối khi validate. Lỗi cấu hình, authentication
   hoặc permission không bị tự retry; transient failure chỉ retry hữu hạn.

### User Story 5 - Chạy quality gate thống nhất (Priority: P1)

**ID**: US5

Là Developer hoặc Reviewer, tôi muốn chạy cùng bộ kiểm tra ở local và CI để biết thay đổi
đủ điều kiện tiếp tục được review hay chưa.

**Why this priority**: Các feature sau cần cơ chế phát hiện regression ngay từ nền dự án.

**Independent Test**: Chạy gate trên checkout hợp lệ, rồi trên các bản sao kiểm thử chứa
lỗi cố ý; dùng fixture riêng và không thay đổi source thật chỉ để tạo lỗi.

**Acceptance Scenarios**:

1. **AC-010 — Quality gate đạt. Given** repository thỏa các rule được công bố,
   **When** chạy quality gate, **Then** format, lint, type check, unit test, contract test,
   kiểm tra cấu hình, secret scan và architecture check đều đạt; coverage report được
   tạo, integration/smoke test chạy được bằng quy trình được công bố.
2. **AC-011 — Quality gate phát hiện lỗi. Given** một vi phạm có chủ đích thuộc mỗi nhóm
   gate, bao gồm contract sai hoặc secret canary tổng hợp, **When** chạy gate tương ứng,
   **Then** trả kết quả thất bại và chỉ rõ rule/test/vị trí liên quan mà không in secret.
   CI không bỏ qua hoặc báo thành công khi một gate bắt buộc lỗi.
3. **AC-014 — CI từ môi trường sạch. Given** commit kích hoạt CI và không có file cấu
   hình local, **When** CI cài dependency đã khóa, tạo cấu hình cùng tài nguyên kiểm thử
   riêng và chạy các gate/test, **Then** hoàn tất không cần credential SaaS, dữ liệu máy
   Developer hoặc thao tác tay; rule local và CI tương đương, kết quả gắn được với commit.

### User Story 6 - Cấu hình an toàn (Priority: P1)

**ID**: US6

Là Developer, tôi muốn biết cấu hình nào cần cung cấp và nhận lỗi rõ ràng mà không phải
chia sẻ secret thật hoặc làm ảnh hưởng môi trường khác.

**Why this priority**: Lỗi cấu hình và rò credential làm mất tính an toàn của mọi luồng sau đó.

**Independent Test**: Validate các cấu hình hợp lệ/sai, chạy hai môi trường kiểm thử tách biệt,
và kiểm tra các bề mặt đầu ra bằng secret tổng hợp; không cần enterprise credential.

**Acceptance Scenarios**:

1. **AC-008 — Thiếu hoặc sai cấu hình. Given** thiếu biến bắt buộc, sai kiểu/định dạng
   hoặc giá trị budget không hợp lệ, **When** API hoặc worker khởi động,
   **Then** tiến trình fail-fast trước khi nhận việc, báo tên trường và cách sửa, không in
   giá trị secret. Cấu hình đúng nhưng dependency chưa sẵn sàng tuân AC-003/AC-025.
2. **AC-012 — Không lộ secret. Given** application, worker, smoke task và các error path
   chạy với secret canary được sinh lúc kiểm thử, **When** kiểm tra tracked files, baseline
   database, log, task message/result và API response, **Then** không có giá trị secret đó
   hoặc credential thật; connection URL chứa password cũng được redact.
3. **AC-020 — Tách development, test, CI. Given** hai test run chạy đồng thời và một
   environment development đang có state, **When** các run tạo/sửa/cleanup state riêng,
   **Then** không truy cập state hay dùng credential của nhau; state development còn
   nguyên. Cấu hình test/CI trỏ về database development hoặc CRM bị từ chối trước mutation.
4. **AC-026 — Context truy cập local. Given** chế độ development được bật tường minh
   với identity và isolation context riêng, **When** gửi smoke/query request hợp lệ rồi
   gửi request thiếu quyền hoặc sai context, **Then** request hợp lệ được xử lý, request
   không hợp lệ bị từ chối không lộ state; log/audit thao tác ghi actor, action, context và
   result đã redact. Cấu hình local không cho phép truy cập ngoài phạm vi đã công bố.

### User Story 7 - Tách operational database và CRM demo (Priority: P1)

**ID**: US7

Là Developer, tôi muốn hai database có identity và mục đích riêng để việc discovery ở F001
không nhầm dữ liệu nội bộ của Data Platform thành dữ liệu doanh nghiệp.

**Why this priority**: Sự tách biệt cần tồn tại trước khi có connector hoặc dữ liệu CRM.

**Independent Test**: Kiểm tra identity/configuration không chứa secret và đích migration
của hai database; không đăng ký source, kiểm tra credential CRM hay discover schema.

**Acceptance Scenarios**:

1. **AC-009 — Tách hai database. Given** core environment đang chạy,
   **When** đối chiếu tài nguyên operational và CRM demo, **Then** tên, connection
   configuration và mục đích khác nhau; chỉ operational nhận migration ứng dụng,
   CRM chưa bị đăng ký làm source và không cần seed dataset nghiệp vụ.
2. **AC-024 — Cấu hình nhầm cùng database. Given** cấu hình operational và CRM trỏ
   cùng identity database dù label khác nhau, **When** validate/bootstrap,
   **Then** từ chối cấu hình với lỗi đã redact trước migration hoặc mutation, không chỉ
   dựa vào tên biến cấu hình để coi chúng là hai nguồn khác nhau.

### User Story 8 - Codebase mở rộng được cho 5 layer (Priority: P2)

**ID**: US8

Là Maintainer, tôi muốn có boundary và hướng phụ thuộc kiểm tra được để thêm layer mà
không phải di chuyển code hiện có hoặc viết lại lõi ứng dụng.

**Why this priority**: Đây là điều kiện phát triển dài hạn, sau khi các hành vi chạy nền đã rõ.

**Independent Test**: Review cấu trúc và hướng dẫn mở rộng, rồi chạy architecture check
với fixture import hợp lệ và vi phạm; không thêm business module giả vào sản phẩm.

**Acceptance Scenarios**:

1. **AC-021 — Boundary và mở rộng. Given** nền chung có namespace platform,
   boundary Layer 1, phạm vi shared và composition root theo constitution,
   **When** Reviewer kiểm tra đường mở rộng cho F001 và Layer 2–5, đồng thời chạy
   fixture domain → infrastructure hoặc import internal code xuyên layer,
   **Then** cách mở rộng không cần đổi project root/namespace hiện có; import sai bị
   architecture check từ chối với dependency path rõ. Không cần tạo toàn bộ layer rỗng
   hoặc entity nghiệp vụ tương lai.

### User Story 9 - Tài liệu vận hành cho Developer (Priority: P2)

**ID**: US9

Là Developer mới, tôi muốn một điểm vào tài liệu để bootstrap, vận hành và xử lý các lỗi
local mà không phụ thuộc người đã cài máy đầu tiên.

**Why this priority**: Tài liệu đã kiểm chứng giúp bàn giao và lặp lại demo độc lập.

**Independent Test**: Một người không viết hướng dẫn dùng checkout/tài nguyên kiểm thử
sạch để đi qua các thao tác được công bố và ghi bước nào cần hỏi thêm.

**Acceptance Scenarios**:

1. **AC-015 — Tài liệu có thể thực hiện. Given** revision đã có core environment,
   **When** Developer làm theo tài liệu, **Then** thực hiện được chuẩn bị cấu hình, cài
   dependency, start, migration, health, API docs, smoke task, quality gate/test, xem log,
   stop/restart và xử lý lỗi local điển hình; không có lệnh giả hoặc bước chưa kiểm chứng.
   Tài liệu OpenAPI/Swagger truy cập được và mô tả đúng contract thực tế.
2. **AC-022 — Contract được công bố và validate. Given** các contract nền, tài liệu API
   và ví dụ input/result của cùng revision, **When** validate health, error, version/context
   và smoke task bằng dữ liệu hợp lệ cùng dữ liệu sai schema/version,
   **Then** dữ liệu hợp lệ được chấp nhận; dữ liệu sai bị từ chối trước xử lý bằng lỗi chung,
   API docs khớp contract, không sinh schema nghiệp vụ ngoài F000.

### Edge Cases

| ID | Tình huống | Expected behavior và tiêu chí liên quan |
| --- | --- | --- |
| EC-001 | Operational database chưa sẵn sàng khi API start | Không healthy giả; chờ hữu hạn hoặc báo unavailable; lần kiểm tra sau phản ánh phục hồi. AC-003, AC-025. |
| EC-002 | Broker chưa sẵn sàng khi worker start | Worker không nhận là đã sẵn sàng; lỗi dependency và budget được quan sát. AC-025. |
| EC-003 | Worker bị dừng khi đang xử lý | Giữ logical task, attempt và lịch sử; retry/resume hữu hạn hoặc terminal failure, không success giả. AC-019. |
| EC-004 | Migration revision không tương thích build | Phát hiện current/expected revision; chặn thao tác cần schema, không tự reset. AC-017. |
| EC-005 | Port bị chiếm | Dừng bước lỗi có hướng xử lý; không kill ứng dụng khác. AC-023. |
| EC-006 | Biến thiếu/sai kiểu, định dạng hoặc timeout | Fail-fast đã redact trước khi nhận việc. AC-008. |
| EC-007 | Bootstrap hoặc upgrade lặp lại | Không tạo tài nguyên, schema hay revision trùng. AC-005, AC-013. |
| EC-008 | Volume từ revision cũ | Giữ dữ liệu; upgrade hỗ trợ hoặc báo không tương thích kèm hướng phục hồi. AC-017. |
| EC-009 | CI không có cấu hình local | Tự chuẩn bị cấu hình test theo mẫu; không fallback về tài nguyên máy Developer. AC-014, AC-020. |
| EC-010 | Error chứa URL có password | Redact toàn bộ giá trị nhạy cảm trước mọi đầu ra; vẫn nhận diện loại lỗi. AC-012, AC-016. |
| EC-011 | Operational và CRM dùng chung đích | Từ chối identity trùng trước migration; không chấp nhận chỉ vì label khác. AC-024. |
| EC-012 | Test song song dùng chung state | Cách ly theo run, từ chối đích không an toàn; cleanup không chạm run khác. AC-020. |
| EC-013 | Import framework vào domain hoặc internal code xuyên layer | Architecture gate phát hiện dependency sai, kể cả qua fixture khi layer chưa hiện thực. AC-021. |
| EC-014 | Submit trùng key hoặc key bị dùng với payload khác | Cùng input trả task cũ; input khác báo conflict; chỉ một kết quả có hiệu lực. AC-018. |
| EC-015 | Worker off nhưng database/broker healthy | Health nêu rõ phạm vi kiểm tra; smoke vẫn queued/timed out, không suy ra worker healthy. AC-002, AC-007. |
| EC-016 | Contract version sai hoặc task ID/context không hợp lệ | Lỗi contract/access an toàn, không thực thi hoặc tiết lộ state ngoài scope. AC-022, AC-026. |

## Requirements *(mandatory)*

### Functional Requirements

Các FR-001–FR-017 giữ mã từ prompt; các mã sau bổ sung nghĩa vụ đã xuất hiện trong user
story, constitution hoặc edge case. MUST/MUST NOT dùng theo constitution.

- **FR-001 — Reproducible bootstrap**: MUST cung cấp một quy trình từ clean checkout
  trên prerequisite đã công bố, không yêu cầu tạo database/queue hay chỉnh container
  thủ công. Không tái khởi tạo hoặc ghi đè Spec Kit/constitution sẵn có. (AC-001, AC-023)
- **FR-002 — Core runtime**: MUST chạy được API, background worker, operational
  database, message broker và database CRM demo tách biệt; việc khởi tạo tài nguyên nằm
  trong quy trình bootstrap. (AC-001, AC-009)
- **FR-003 — Health contract**: MUST có health response ổn định với overall status,
  application name/version, trạng thái operational database và broker, observation time,
  correlation context và phạm vi kiểm tra. Dependency bắt buộc lỗi hoặc schema không
  tương thích MUST NOT được thể hiện là healthy. (AC-002, AC-003, AC-017)
- **FR-004 — API documentation**: MUST công bố tài liệu OpenAPI/Swagger sinh từ
  contract và ví dụ đủ để Developer thực hiện luồng F000. (AC-015, AC-022)
- **FR-005 — Migration foundation**: MUST có baseline revision, quy trình upgrade từ
  database trống, nhận diện current/expected revision và upgrade lặp an toàn. Migration
  MUST NOT tạo domain schema dành cho source/discovery/metadata. (AC-004, AC-005)
- **FR-006 — Worker smoke flow**: MUST cho phép gửi, nhận ID, quan sát trạng thái và
  kết quả định trước của một tác vụ tổng hợp qua API/application, broker và worker.
  Tác vụ MUST chạy ngoài HTTP request, có deadline, không business logic hoặc nguồn
  ngoài; chỉ success sau khi có kết quả hợp lệ. (AC-006, AC-007, AC-019, AC-025)
- **FR-007 — Configuration validation**: MUST có mẫu cấu hình và mô tả biến bắt buộc,
  scope, default local và budget. Thiếu/sai cấu hình MUST fail-fast đã redact; dependency
  tạm lỗi được phân biệt với config lỗi và quan sát được trong budget hữu hạn. (AC-008,
  AC-015, AC-025)
- **FR-008 — Secret protection**: MUST NOT commit credential thật hoặc để credential
  runtime xuất hiện plaintext trong baseline DB, log, trace, API, task message/result hay
  fixture đã lưu. Credential local chỉ dành cho dữ liệu local, được cung cấp/sinh ở
  runtime; kiểm tra rò rỉ dùng canary tổng hợp. (AC-011, AC-012)
- **FR-009 — Structured logging**: MUST có operation, state/status, correlation ID,
  duration và error code khi lỗi cho API và worker. Context MUST đi xuyên submit,
  execution và result; log xác định được run/environment mà không chứa secret.
  (AC-006, AC-012, AC-016)
- **FR-010 — Standard error foundation**: MUST có một envelope nền gồm code ổn định,
  message đã redact, retryable, timestamp và correlation context, dùng nhất quán cho
  lỗi cấu hình, validation, dependency, timeout và conflict trong phạm vi F000.
  Không xây toàn bộ error catalog nghiệp vụ Layer 1. (AC-008, AC-016, AC-018, AC-022)
- **FR-011 — Quality automation**: MUST có gate local và CI dùng cùng rules: formatting,
  lint, type check, unit/contract tests, coverage report, project configuration validation,
  secret scan và architecture check; mỗi gate bắt buộc lỗi MUST khiến kết quả chung
  thất bại. (AC-010, AC-011, AC-014, AC-021)
- **FR-012 — Test foundation**: MUST có ví dụ chạy được cho unit, contract và
  integration/smoke; fixture tổng hợp tái lập và traceability tới AC. Integration/smoke
  MUST xác minh core dependency thật trong môi trường kiểm thử riêng; test nền
  không được thay bằng manual demo hoặc chỉ fake toàn bộ luồng. (AC-004, AC-006,
  AC-010, AC-014, AC-020, AC-022)
- **FR-013 — Clean restart**: MUST dừng/start/re-bootstrap theo tài liệu mà không sửa
  tài nguyên bằng tay, không mất state có chủ đích và không tạo duplicate migration
  hoặc logical task. (AC-005, AC-013, AC-018)
- **FR-014 — Environment isolation**: MUST tách identity, configuration, credential và
  state của development, test, CI và các test run song song. Operational database và
  CRM MUST là hai đích logic khác nhau; migration ứng dụng chỉ đi vào operational,
  không cần kiểm tra credential nguồn CRM. Cấu hình dùng nhầm đích bị từ chối trước
  mutation. (AC-009, AC-020, AC-024)
- **FR-015 — Architecture boundary**: MUST giữ namespace toàn platform, boundary
  Layer 1, shared có owner/phạm vi rõ, composition root và dependency direction theo
  constitution. Có architecture check thực thi và hướng dẫn thêm layer/F001 mà không
  di chuyển project root; không tạo abstraction hoặc business entity để dự phòng.
  (AC-021)
- **FR-016 — Version identification**: MUST xác định application/build version nhất quán
  ở runtime và health, truy vết được về revision dùng để build/test. Version ứng dụng
  và revision migration là hai giá trị khác nhau, quan hệ tương thích được công bố.
  (AC-002, AC-014, AC-017, AC-022)
- **FR-017 — No heavy external dependency**: MUST bootstrap, chạy và kiểm thử core
  không cần Airbyte, OpenMetadata, Keycloak, Vault, MinIO, Neo4j, pgvector, MCP server,
  LLM provider, Google Drive hoặc Internet API nghiệp vụ. Không cài chúng chỉ để chuẩn
  bị cho feature sau. Việc tải dependency/image để cài môi trường không phải dependency
  nghiệp vụ runtime. (AC-001, AC-006, AC-014)
- **FR-018 — Developer documentation**: MUST có điểm vào tài liệu cho prerequisite,
  cấu hình, bootstrap, migration, API docs/health, smoke, test/gate, log, stop/restart và
  troubleshooting; mỗi bước được kiểm chứng trên revision bàn giao. (AC-015, AC-023)
- **FR-019 — Local access and audit**: MUST có chế độ development bật tường minh,
  identity cho thao tác smoke/query và isolation context của environment; validate quyền
  truy cập/context và ghi audit tối thiểu actor/action/target/result. Không cần production
  identity provider, user management hoặc engine RBAC. Endpoint diagnostic nào được
  phép anonymous MUST được định nghĩa tường minh trong plan với response đã redact.
  Service và database chỉ expose trong phạm vi local/CI đã công bố. (AC-012, AC-020, AC-026)
- **FR-020 — Foundation contracts**: MUST công bố, version và validate các contract
  nền trong mục tiếp theo trước implementation; input/version sai bị từ chối trước
  xử lý. Producer-consumer có contract tests; không truyền ORM/internal entity hay
  secret trong message. (AC-016, AC-022)
- **FR-021 — Smoke reliability**: MUST giữ logical task ID, idempotency key, attempt,
  state, deadline, error và correlation context đủ để replay/restart an toàn trong thời
  gian lưu đã công bố. Retry hữu hạn cho transient error; terminal state không bị đổi
  bởi completion muộn. Đảm bảo một kết quả có hiệu lực, không tuyên bố physical delivery
  đúng một lần. (AC-007, AC-018, AC-019, AC-025)
- **FR-022 — Migration safety**: MUST thể hiện current/expected revision, failure và
  incompatibility, ngăn nhiều tiến trình áp dụng baseline cạnh tranh không kiểm soát;
  hướng phục hồi phải bảo toàn dữ liệu và không dựa vào reset tự động. (AC-004, AC-005,
  AC-013, AC-017)
- **FR-023 — Reproducible versions**: MUST khóa runtime/dependency/image theo
  constitution, có lock file, version matrix và cấu hình mẫu; kiểm tra local/CI không
  tự cập nhật dependency để che sai lệch. Ghi version fixture và môi trường dùng trong
  evidence; không dùng image tag latest cho demo/CI. (AC-001, AC-010, AC-014, AC-015)

### Minimum Foundation Contracts

Đây là yêu cầu nội dung và hành vi của contract, không phải định nghĩa class, đường dẫn
endpoint hoặc schema triển khai cuối cùng. Plan sẽ cụ thể hóa schema máy kiểm tra được.

| Contract | Thông tin phải biểu diễn | Producer → consumer |
| --- | --- | --- |
| Health response | Trạng thái, tên/version, observation time, dependency status, phạm vi kiểm tra, correlation context; lỗi đã redact | Ứng dụng → Developer, test và giám sát local |
| Standard error | Code ổn định, message an toàn, retryable, timestamp, correlation context; không credential/raw exception | API/application/worker → caller và công cụ kiểm tra |
| Correlation/trace context | Identifier được giữ khi hợp lệ hoặc sinh mới, liên hệ task và environment; context không thay thế quyền truy cập | Request → application → worker → result/log |
| Application/build identity | Version hiển thị và reference đến revision; phân biệt migration revision | Build/runtime → health, log và test evidence |
| Smoke input/result/status | Schema version, logical task ID, idempotency key, input tổng hợp, actor/isolation context, state, attempt/deadline, kết quả hoặc error, timestamps | Developer/API → worker → ứng dụng/Developer |
| Contract version convention | Version hỗ trợ, cách từ chối incompatible version, trách nhiệm producer-consumer | Tất cả consumer của contract nền |

Mỗi contract áp dụng tập trường constitution phù hợp: schema_version, producer, context
tenant/environment, correlation_id và timestamp; idempotency_key cho smoke mutation.
Đối với health/error, plan MUST ghi rõ trường không áp dụng; không chèn dữ liệu giả chỉ
để đủ envelope. Reference/checksum dành cho payload ngoài message không cần xuất hiện
khi chỉ có smoke payload nhỏ. Provenance của F000 là build, actor, environment và task;
không tạo domain Evidence hay ProcessingPlan.

Trạng thái smoke phải phân biệt chưa thực thi, đang thực thi, thành công, thất bại và
hết thời hạn. Tên enum, transport, HTTP status, default budget, retention và cách lưu
được chốt trong plan, nhưng không được thay đổi các hành vi AC-006–AC-007, AC-018–AC-019.

### Non-functional Requirements

- **NFR-001 — Reproducibility**: Cùng revision, dependency khóa và configuration tương
  đương MUST cho cùng kết quả acceptance; ít nhất hai lần bootstrap sạch và một lần
  restart được ghi nhận theo nền tảng được hỗ trợ. (AC-001, AC-013, AC-014)
- **NFR-002 — Security**: Không có credential thật trong repository; credential runtime
  được redact, tài nguyên và test run được cách ly, phạm vi expose chỉ local/CI;
  không cần credential SaaS để chứng minh. (AC-008, AC-012, AC-020, AC-026)
- **NFR-003 — Maintainability**: Boundary được kiểm tra tự động, cấu hình và command có
  điểm vào tài liệu thống nhất; mở rộng F001/Layer 2–5 không cần đổi namespace nền
  hoặc import hạ tầng trực tiếp vào domain/application. (AC-015, AC-021)
- **NFR-004 — Testability**: Mỗi FR có AC và verification tương ứng; bộ test phải chứa
  ít nhất một kiểm tra thực thi ở mỗi mức unit, contract, integration/smoke. Fixture
  không dựa vào dữ liệu CRM thật hoặc Internet API. (AC-010, AC-011, AC-014, AC-022)
- **NFR-005 — Observability**: Mọi lần submit/execution/error thuộc F000 phải nối được
  bằng correlation và task ID; Developer nhận diện service/dependency lỗi từ health/log
  đã redact, có duration và số attempt khi áp dụng. (AC-003, AC-016, AC-019, AC-026)
- **NFR-006 — Bounded execution**: Bootstrap wait, dependency probe, smoke execution
  và quan sát kết quả MUST có budget hữu hạn, cấu hình được và được kiểm chứng cả
  success/timeout. Plan chốt số cụ thể cùng profile máy và phép đo trước implementation;
  không áp NFR production-scale, độ trễ phân loại hoặc 10.000 assets của SRS vào F000.
  (AC-001, AC-003, AC-006, AC-007, AC-025)

### Key Entities *(include if feature involves data)*

Các khái niệm sau mô tả thông tin cần quan sát, không quy định bảng database hoặc class:

- **Environment Configuration**: Profile local/test/CI, prerequisite, identity tài nguyên,
  credential reference/runtime input, budget và isolation context đã validate.
- **Application Build**: Tên/version, revision nguồn và phạm vi migration tương thích.
- **Health Observation**: Kết quả kiểm tra tại một thời điểm, dependency status và
  correlation context; không phải hồ sơ DataSource hoặc connection test nghiệp vụ.
- **Migration Baseline**: Revision mục tiêu/hiện tại, owner namespace và kết quả áp dụng.
- **Smoke Execution**: Logical task, payload tổng hợp, actor/context, key, trạng thái,
  attempt, deadline, result/error và liên hệ log; không phải ConnectorRun của F001.
- **Verification Evidence**: Revision/configuration đã dùng, kết quả gate/test/coverage và
  thao tác demo đã kiểm chứng; là tài liệu kiểm thử, không phải domain Evidence Layer 1.

## Success Criteria *(mandatory)*

### Measurable Outcomes

Các con số dưới đây đo độ đầy đủ và khả năng tái lập, không đặt throughput production.
Ngưỡng thời gian máy cụ thể được quản lý theo NFR-006.

- **SC-001**: Ít nhất một Developer không viết hướng dẫn hoàn tất toàn bộ luồng onboarding
  trong hai lần checkout/môi trường sạch theo các nền tảng hỗ trợ, với 0 bước tạo tài nguyên
  hay sửa service thủ công và 0 hướng dẫn ngoài tài liệu. (AC-001, AC-015)
- **SC-002**: 100% trường hợp nghiệm thu “sẵn sàng”, “kho vận hành không khả dụng”,
  “kênh gửi việc không khả dụng” và “revision không tương thích” phản ánh đúng tình
  trạng thực tế, không có báo khỏe giả. (AC-002, AC-003, AC-017)
- **SC-003**: Khởi tạo revision thành công trên môi trường trống, chạy lại thành công
  ít nhất hai lần và restart một lần mà không tạo trạng thái trùng hoặc làm mất revision.
  Trường hợp revision sai có hướng khôi phục rõ. (AC-004, AC-005, AC-013, AC-017)
- **SC-004**: Một tác vụ nền hợp lệ hoàn tất đúng kết quả định trước trong budget; các
  tình huống worker dừng, ngắt giữa chừng và quá hạn không báo success giả. Submit lặp
  và đồng thời cùng key tạo đúng một kết quả có hiệu lực. (AC-006, AC-007, AC-018,
  AC-019, AC-025)
- **SC-005**: Bộ gate local và CI đều đạt trên revision sạch; mỗi nhóm vi phạm cố ý thuộc
  gate bắt buộc đều bị phát hiện. Có coverage report và bằng chứng kiểm thử cho từng
  AC áp dụng, không dùng manual demo thay automated verification. (AC-010, AC-011, AC-014)
- **SC-006**: Số credential SaaS/nguồn doanh nghiệp hoặc platform tích hợp bổ sung cần
  để chạy core sau khi cài dependency là 0. (AC-001, AC-006, AC-014)
- **SC-007**: Số lần secret canary xuất hiện trên các bề mặt được kiểm tra là 0, bao gồm
  cả URL kết nối trong error path; mọi fixture đã lưu đều là tổng hợp. (AC-012, AC-016)
- **SC-008**: Tài nguyên operational và CRM có identity riêng; cấu hình trùng bị chặn.
  Hai test run đồng thời không tác động state của nhau hoặc development. (AC-009,
  AC-020, AC-024)
- **SC-009**: 100% thao tác smoke/error được kiểm tra nối được từ request đến execution
  hoặc lỗi bằng context; request không hợp lệ về quyền/context bị từ chối và audit
  không lộ dữ liệu ngoài scope. (AC-016, AC-026)
- **SC-010**: Reviewer xác nhận đường mở rộng F001 và thêm layer tiếp theo cần 0 lần
  đổi namespace/project root hiện hữu; architecture check phát hiện các fixture vi
  phạm dependency direction và import internal xuyên layer. (AC-021)
- **SC-011**: Tất cả contract nền có tài liệu phù hợp hành vi; mọi fixture hợp lệ được
  chấp nhận, mọi fixture sai schema/version bị từ chối trước xử lý. (AC-015, AC-022)

## Assumptions

- **A-001 — Nền tảng local**: Hỗ trợ Linux và Windows qua WSL2/Docker Desktop theo
  playbook. Không cam kết worker chạy trực tiếp trên native Windows. Plan công bố
  prerequisite/version/profile máy và verification cho cả hai đường hỗ trợ.
- **A-002 — Mạng cài đặt**: Clone và tải package/image có thể cần Internet hoặc mirror/cache.
  Sau chuẩn bị dependency, hành vi core và test không gọi Internet API nghiệp vụ.
  F000 không cam kết bộ cài air-gapped.
- **A-003 — Development identity**: Chế độ local có identity và environment/tenant context
  tường minh để thỏa constitution; không mở rộng thành production IAM/RBAC. Không
  có dữ liệu doanh nghiệp hoặc tenant thật; đây không phải ngoại lệ bỏ auth hay isolation.
- **A-004 — Chính sách startup/health**: Config sai fail-fast. Config đúng nhưng dependency
  tạm lỗi không tạo healthy giả và phải có chờ hữu hạn/lỗi quan sát được. Health xác minh
  API, operational database và broker; worker được kiểm bằng smoke task, CRM được
  kiểm bằng provisioning/identity, không bằng source connection test của F001.
- **A-005 — Recovery smoke**: Key được scope theo actor/context/environment trong khoảng
  retention đã công bố. Restart thông thường giữ state liên quan; không bao gồm thao
  tác xóa volume có chủ đích. Retry/resume theo budget, một kết quả có hiệu lực; không
  xây durable workflow engine tổng quát hoặc giao diện quản lý run.
- **A-006 — Mức sẵn sàng dữ liệu**: CRM được provision như tài nguyên local riêng;
  seed đầy đủ, source credential testing, discovery và domain schema nằm ở F001.
  Baseline migration có thể chỉ mang nền revision, không cần business table.
- **A-007 — Giá trị chốt tại plan**: Default timeout/retry/retention, HTTP status, tên field/
  enum/schema chi tiết, CI provider, exact dependency versions, cơ chế identity local,
  isolation và lưu smoke state là quyết định implementation. Plan MUST giải quyết chúng
  trước code và giữ nguyên expected behavior đã đặc tả. Coverage report bắt buộc;
  ngưỡng coverage nếu áp dụng được giải thích trong plan, không sao chép ngưỡng của
  toàn SRS Layer 1 cho code bootstrap.

## Dependencies

- **DEP-001**: Constitution v1.0.0 và quyết định kiến trúc toàn platform là đầu vào bắt buộc;
  không có feature ứng dụng tiền nhiệm. Cấu hình Spec Kit hiện hữu được giữ làm nền.
- **DEP-002**: Máy development/CI đáp ứng prerequisite được tài liệu hóa và có quyền
  provision tài nguyên local; dependency và image phải có phiên bản đã pin theo
  constitution. Chọn thư viện và dịch vụ triển khai cụ thể thuộc plan.
- **DEP-003**: Cần repository có CI runner để nghiệm thu AC-014; nếu chưa có runner,
  cấu hình CI chưa đủ để tuyên bố AC-014 đạt. Đây là điều kiện nghiệm thu implementation,
  không cản việc lập đặc tả.
- **DEP-004**: Có Developer/Reviewer thực hiện walkthrough độc lập và ghi evidence;
  việc tạo spec/checklist không đồng nghĩa các AC đã được chạy.

### Handoff cho F001 và ownership

F000 sở hữu cấu hình/runtime/contract nền, health, smoke execution và verification artifacts.
Layer 1 giữ namespace và quyền sở hữu persistence riêng khi thêm nghiệp vụ; các layer khác
không được ghi trực tiếp state nội bộ. Smoke execution là chức năng chẩn đoán nền, không
được trở thành domain model dùng chung của discovery, extraction hay enrichment.

F001 sử dụng nền này để bổ sung DataSource, credential reference, source scope, connection
test, connector run, PostgreSQL metadata adapter, canonical DataAsset/SchemaField,
fingerprint và idempotent discovery. F000 bàn giao điểm mở rộng, quy trình migration,
version/context/error conventions và core runtime; không viết sẵn các thành phần F001.
Layer 2–5 sẽ được thêm qua namespace, public contract và adapter theo constitution.

## Out of Scope

F000 MUST NOT triển khai:

- Source Registry CRUD, đăng ký PostgreSQL source, kiểm tra credential CRM, discovery
  table/column/PK/FK, full sync hoặc CDC.
- Metadata Collector, Metadata Normalizer, DataSource/connector configuration đầy đủ,
  DataAsset, SchemaField, MetadataVersion, Evidence, fingerprint và schema drift nghiệp vụ.
- PDF parsing, REST/OpenAPI discovery, website crawling, MCP Adapter hoặc MCP server.
- Semantic classification, LLM integration, ClassificationProposal, human review,
  ReviewDecision, OpenMetadata publication hoặc ProcessingPlan.
- Entity resolution, enrichment và business logic của Layer 2, 3, 4 hoặc 5.
- Vector database, knowledge graph, object store hoặc tích hợp Airbyte/OpenMetadata.
- Production authentication/authorization, user/role management, Keycloak/Vault,
  web management UI, production deployment, autoscaling, HA hoặc backup platform đầy đủ.
- Full CRM dataset, gold dataset nghiên cứu, benchmark AI, dashboard observability đầy đủ
  hoặc giới hạn tải 20 nguồn/10.000 assets lấy từ SRS.
- Feature plan, tasks hoặc application implementation trong lần chạy specify này.

## Constitution Check

Đánh giá dưới đây là tuân thủ ở cấp đặc tả; plan phải kiểm tra lại thiết kế thực tế.
Các nguyên tắc chưa có đối tượng nghiệp vụ trong F000 được ghi phạm vi áp dụng rõ ràng.

| Nguyên tắc | Áp dụng trong F000 | Bằng chứng phải có khi verify |
| --- | --- | --- |
| I–IV: modular monolith, boundary, ownership | Namespace platform, Layer 1 boundary, composition root, migration ownership; không import xuyên nội bộ layer | FR-014–FR-015; AC-009, AC-020–AC-021, AC-024 |
| V–VI: contract và handoff | Chỉ contract nền; F001 nhận conventions và runtime, chưa có ProcessingPlan hay business event | FR-020; AC-022; Handoff |
| VII: provenance/version | Build/revision, fixture provenance, logical task và replay; không phát sinh asset catalog | FR-016, FR-021, FR-023; AC-014, AC-018 |
| VIII–IX: AI governance, agent scope | F000 không có LLM/agent hay proposal; smoke task không phải AI agent | Out of Scope; AC-001, AC-006, AC-014 |
| X: secret, quyền, isolation | Runtime secret, redaction, identity local, tenant/environment isolation, scope và audit; chưa cần production IAM | FR-008, FR-014, FR-019; AC-012, AC-020, AC-026 |
| XI: recoverability | Smoke idempotent, timeout/retry hữu hạn, attempt/state và restart an toàn; chưa có catalog transaction cần outbox | FR-006, FR-021; AC-007, AC-018–AC-019, AC-025 |
| XII–XIII: test và observability | Unit/contract/integration, secret/boundary checks, log/context/duration và trạng thái dependency | FR-009–FR-012; AC-010–AC-012, AC-016, AC-021 |
| XIV–XV: spec-first, smallest slice | Spec có FR/AC, phạm vi dừng ở bootstrap; không có platform nặng hay domain model dự phòng | FR-017; Dependencies; Out of Scope |

Không có ngoại lệ constitution được đề xuất. Các lựa chọn công nghệ vẫn chịu baseline
của constitution; tên API/Swagger, migration và worker ở đây là capability Developer yêu
cầu, không phải quyết định class, database table hay package implementation.

## Verification and Definition of Done

Mỗi FR/NFR đã tham chiếu AC; plan/tasks MUST nối tiếp AC với test hoặc verification step
có owner. DoD là tiêu chí nghiệm thu tương lai, không phải checklist đã chạy tại bước specify.

1. Spec được review, plan/tasks/analyze nhất quán với constitution và phạm vi F000.
2. AC-001–AC-026 cùng SC-001–SC-011 được chứng minh trên revision bàn giao; có
   evidence cho bootstrap, health, migration, worker, failure paths và restart.
3. Unit/contract/integration-smoke, secret/boundary/isolation checks chạy tự động;
   health/error/schema tests bao phủ cả hợp lệ và lỗi; coverage report được tạo.
4. CI chạy sạch không dùng cấu hình local hoặc credential SaaS; local và CI dùng cùng
   rules. Bằng chứng walkthrough không thay automated test.
5. Operational/CRM/test/CI không dùng nhầm identity hoặc credential; config và runtime
   output được kiểm tra không lộ secret.
6. Tài liệu API và Developer đã được thử thực tế; prerequisite, version matrix, mẫu cấu
   hình, budget, retention, migration recovery và limitation được công bố.
7. Architecture review và automated check xác nhận có thể bắt đầu F001 mà không đổi
   project root/namespace; không có code nghiệp vụ ngoài phạm vi.

## Source References and Scope Decisions

Đã đọc lại nội dung văn bản và bảng của hai tab vào 2026-09-09; không suy diễn nội dung
hình ảnh nhúng. Nội dung hai tab khớp bản đã đọc trong cuộc hội thoại trước.

- **SRC-01 — Prompt F000 của người dùng**: Các mục 1–14 trong tệp đính kèm yêu cầu
  hiện tại là nguồn trực tiếp của 9 user story, FR-001–FR-017 và AC-001–AC-014.
- **SRC-02 — [Project Constitution v1.0.0](../../.specify/memory/constitution.md)**:
  Quy tắc bắt buộc cho toàn 5 layer, boundary, contract, security, reliability và verification.
- **SRC-03 — [Thiết kế chi tiết Layer 1](https://docs.google.com/document/d/1rdn0h4DvEFpGz8LaisSaM_M2Ry1ietCNhWIXQPpkswo/edit?tab=t.j30ogxogjd7p)**:
  Mục 2.3, 3.2, 6.1–6.3, 6.6–6.8, 7 và 8 cung cấp bối cảnh về state, adapter, lỗi,
  secret, version và kiểm thử. Các yêu cầu M01–M09 và NFR toàn Layer 1 là đích sau
  bootstrap, không phải tiêu chí hoàn thành F000.
- **SRC-04 — [Quy trình phát triển layer 1](https://docs.google.com/document/d/1rdn0h4DvEFpGz8LaisSaM_M2Ry1ietCNhWIXQPpkswo/edit?tab=t.x267mhyuwddx)**:
  Mục 1, 3.3, 4–9, 13–17 xác định F000, cấu trúc mở rộng cả 5 layer, hai database,
  health/migration/smoke, dependency theo feature, quality gates và bảo vệ nền.

Quyết định phạm vi khi đọc chéo tài liệu:

- Giữ “bootstrap + contracts” của playbook ở mức contract nền mà prompt liệt kê; không
  đưa canonical model, DataAsset hay ProcessingPlan từ phase contracts rộng của SRS
  vào F000.
- “Tạm hoãn hardening” không bỏ secret protection, identity/isolation local, audit hoặc
  idempotency mà constitution và prompt yêu cầu.
- Bộ source đầy đủ, Airbyte spike, dataset CRM tuần đầu và layer workflow trong tài liệu
  là ngữ cảnh lộ trình; F000 chỉ provision core, không chạy các nghiệp vụ đó.
- Các con số timeout, version thư viện và cách wiring trong tài liệu là đầu vào cho plan;
  spec giữ expected behavior và tiêu chí kiểm chứng, không chép bootstrap command
  hoặc tự thiết kế bảng/class.
