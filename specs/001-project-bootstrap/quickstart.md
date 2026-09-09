# Quickstart Validation Guide — F000

Guide này là executable acceptance runbook mà implementation F000 phải làm đúng. Nó không
thay thế automated tests. Command `scripts/dev.py` được tạo ở implementation phase; ở thời
điểm lập plan repository chưa có application code để chạy các bước dưới đây.

## 1. Prerequisites

- Git.
- Docker Engine + Docker Compose v2 trên Linux, hoặc Docker Desktop + WSL2 trên Windows.
- uv `0.12.7`.
- Tối thiểu 4 CPU, 8 GiB RAM cấp cho Docker và 10 GiB disk trống.
- Internet hoặc package/image mirror chỉ cần cho lần tải đầu.
- Các port local do `doctor` công bố chưa bị chiếm; script không dừng process khác.

Kiểm tra công cụ và checkout:

```bash
git status --short
uv --version
docker version
docker compose version
uv run --frozen python scripts/dev.py doctor --profile development
```

Expected: doctor xác nhận platform/version/port hợp lệ, operational identity khác CRM identity
và không in secret/DSN. Nếu prerequisite hoặc port sai, command non-zero, chỉ rõ cách sửa và
chưa tạo/mutate resource.

## 2. Clean bootstrap

Từ checkout sạch, không tạo DB/queue/secret bằng tay:

```bash
uv sync --frozen --all-groups
uv run --frozen python scripts/dev.py bootstrap --profile development
```

Expected trong 120 giây sau khi image/dependency đã cache:

- Secret/config local được sinh trong path bị Git ignore và không in ra terminal.
- Operational PostgreSQL, CRM PostgreSQL, Redis, API và worker chạy healthy theo scope riêng.
- Baseline `f000_0001` chỉ có trên operational DB.
- API chỉ publish tại `http://127.0.0.1:8000`.
- Không yêu cầu Airbyte/OpenMetadata/LLM/MCP/credential SaaS.

Lưu evidence đã redact:

```bash
uv run --frozen python scripts/dev.py evidence --scenario clean-bootstrap
git status --short
```

Expected: evidence có commit/build/dependency/image digest/profile/elapsed time; Git chỉ hiện
artifact được chủ đích track, không có `.env.local` hay `.secrets`.

## 3. Health, docs và error contract

```bash
uv run --frozen python scripts/dev.py health --expect healthy
uv run --frozen python scripts/dev.py open-docs --print-url
uv run --frozen python scripts/verify_contracts.py
```

Expected:

- `GET /health` trả 200, contract `1.0`, build/git revision, operational DB/broker/
  migration status, UTC observation time và correlation ID.
- Scope nói rõ worker execution và CRM provisioning chưa được kiểm bằng health.
- Swagger/OpenAPI có đúng health + hai smoke operation, không có API nghiệp vụ Layer 1.
- Generated OpenAPI semantic-match [contracts/openapi.yaml](./contracts/openapi.yaml).

Error/context validation:

```bash
uv run --frozen python scripts/dev.py verify --scenario contract-errors
```

Expected: malformed/version/auth/context cases trả common error với 400/401/403/422 phù hợp;
message đã redact, correlation header/body khớp, không có raw stack/secret.

## 4. Migration acceptance

```bash
uv run --frozen python scripts/dev.py migrate --profile development
uv run --frozen python scripts/dev.py migrate --profile development
uv run --frozen python scripts/dev.py migration-status --profile development
```

Expected: cả hai lần thành công, current/expected đều `f000_0001`, không tạo schema/data
trùng. CRM vẫn không có Alembic/platform schema.

Chạy suite migration biệt lập:

```bash
uv run --frozen python scripts/dev.py verify --scenario migration
```

Suite phải tạo operational DB trống, gửi hai upgrade đồng thời, xác nhận một effective
application và tiến trình kia wait/controlled error trong lock budget 10 giây. Suite cũng
đưa revision sai vào DB test, xác nhận readiness/task bị chặn và dữ liệu không bị auto-reset.

## 5. Worker smoke happy path

```bash
uv run --frozen python scripts/dev.py smoke \
  --nonce 2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1 \
  --idempotency-key quickstart-00000001 \
  --wait
```

Expected:

- Submit trả logical task ID trước khi worker hoàn tất.
- State đi `queued → running → succeeded` trong deadline 60 giây.
- Result là `probe=pong` và SHA-256 đúng canonical input.
- Correlation/task ID nối được API log, queue processing, audit và result.
- Token không xuất hiện trong command output/log/message/DB.

Script đọc bearer token từ secret file và tự gửi configured environment/tenant; hướng dẫn
không yêu cầu copy/in token lên terminal.

## 6. Idempotency, conflict và concurrent delivery

Lặp cùng command/key/payload, kể cả sau restart API/worker:

```bash
uv run --frozen python scripts/dev.py restart --roles api worker
uv run --frozen python scripts/dev.py smoke \
  --nonce 2b568c16-5be1-4d8d-9e4c-b8ba37c4d5f1 \
  --idempotency-key quickstart-00000001 \
  --wait
```

Expected: nhận đúng task ID/kết quả cũ, không tăng số effective result.

Chạy automated race/conflict:

```bash
uv run --frozen python scripts/dev.py verify --scenario idempotency
```

Expected: concurrent same key/body có một logical run; same key/different nonce trả 409; queue
duplicate/redelivery không tạo second result hoặc đổi terminal state.

## 7. Dependency and crash recovery

### Worker stopped

```bash
uv run --frozen python scripts/dev.py stop --role worker
uv run --frozen python scripts/dev.py health --expect healthy
uv run --frozen python scripts/dev.py smoke \
  --nonce 85f4d606-0860-46fd-a5be-7d4befbbcb20 \
  --idempotency-key worker-down-0001
```

Expected: health vẫn healthy vì response nêu worker ngoài scope; smoke có task ID và ở queued,
không success. Start worker trước deadline có thể hoàn tất; nếu quá deadline, status là
`timed_out`. Sau đó:

```bash
uv run --frozen python scripts/dev.py start --role worker
```

### Broker stopped

```bash
uv run --frozen python scripts/dev.py stop --role broker
uv run --frozen python scripts/dev.py health --expect degraded
uv run --frozen python scripts/dev.py verify --scenario publish-unconfirmed
uv run --frozen python scripts/dev.py start --role broker
```

Expected: health 503/degraded; submit không báo success, kết thúc publish operation ≤5 giây,
trả 503 với durable run ID/status URL khi row đã tạo. Same-key retry sau broker recovery
publish lại logical run hoặc run hết deadline chuyển timed_out.

### Operational database stopped

```bash
uv run --frozen python scripts/dev.py stop --role operational-db
uv run --frozen python scripts/dev.py health --expect unhealthy
uv run --frozen python scripts/dev.py start --role operational-db
uv run --frozen python scripts/dev.py health --expect healthy
```

Expected: health 503/unhealthy trong DB fault, không raw connection string; lần mới sau restore
trở lại healthy.

### Worker crash in progress

```bash
uv run --frozen python scripts/dev.py verify --scenario worker-crash
```

Expected: run vẫn truy vết được; same execution token retry hữu hạn hoặc run kết thúc failed/
timed_out. Không success giả, không mất row, completion muộn không đổi terminal state.

## 8. Access, audit, isolation and secret canary

```bash
uv run --frozen python scripts/dev.py verify --scenario access-isolation
uv run --frozen python scripts/dev.py verify --scenario secret-canary
uv run --frozen python scripts/dev.py verify --scenario parallel-runs
```

Expected:

- Thiếu/sai token → 401; đúng token nhưng sai environment/tenant → 403 trước task query.
- Run ngoài context trả 404 và không lộ state.
- Audit có actor/action/context/result/correlation đã redact.
- Canary không xuất hiện trong tracked files, DB, logs, queue, API hoặc task result.
- Hai isolated Compose run đồng thời không chạm nhau hoặc development; cleanup một run không
  xóa resource/state run khác.
- Config operational/CRM trùng identity bị từ chối trước migration.

## 9. Unified quality gate

```bash
uv run --frozen python scripts/dev.py quality
uv run --frozen python scripts/dev.py verify --profile integration
```

Expected: lock, Ruff format/lint, mypy, unit/contract/security/architecture, line/branch
coverage ≥85%, Compose config, detect-secrets và integration/smoke đều pass. Coverage XML,
JUnit/evidence gắn với commit được tạo.

Negative gate fixtures:

```bash
uv run --frozen python scripts/dev.py verify --scenario gate-failures
```

Expected: mỗi fixture format/lint/type/test/contract/config/secret/architecture sai làm đúng
gate non-zero, nêu rule/path nhưng không in canary. CI phải gọi cùng `quality` và `verify`.

## 10. Restart and cleanup

```bash
uv run --frozen python scripts/dev.py restart --profile development
uv run --frozen python scripts/dev.py health --expect healthy
uv run --frozen python scripts/dev.py migration-status --profile development
uv run --frozen python scripts/dev.py down --profile development
```

Expected: restart giữ volume, revision và idempotency result; không nhân resource, không cần
sửa DB. `down` dừng đúng Compose project và giữ volume. Xóa volume/reset dữ liệu không nằm
trong quickstart và không được bootstrap tự thực hiện.

## 11. Independent walkthrough evidence

Người không viết runbook thực hiện Sections 1–10 trên:

1. Linux x86-64.
2. Windows qua WSL2 + Docker Desktop.
3. Hai clean resource namespace độc lập và một restart.

Mỗi evidence record ghi platform/tool versions, image digest, commit SHA, start/end/elapsed,
command exit status, manual intervention count và sanitized artifact links. AC-014 chỉ được
đánh dấu đạt khi GitHub Actions chạy trên commit thật; file workflow tồn tại chưa đủ.

## Troubleshooting expectations

| Fault | Required output; forbidden action |
| --- | --- |
| Port occupied | Nêu port và cách chọn port khác; không kill process |
| Invalid/missing config | Nêu field/code đã redact; không start/mutate |
| DB/broker unavailable | Kết thúc trong budget, status đúng; không loop vô hạn |
| Revision mismatch | Nêu current/expected và runbook recovery; không stamp/drop/reset |
| Existing old volume | Preserve, migrate nếu supported hoặc stop có kiểm soát |
| Worker absent/crashed | Queue/run status hữu hạn; không đánh dấu success |
| Local secret missing | Regenerate qua explicit bootstrap path; không dùng hard-coded fallback |

Nếu một command trong guide không chạy đúng ở revision bàn giao, AC-015 chưa đạt; tài liệu và
implementation phải được sửa trong cùng thay đổi.
