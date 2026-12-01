# Mô hình dữ liệu: L1-M03 — Connection Validation & Source Discovery

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m03_validation_discovery`](../../src/data_platform/layer1_integration/m03_validation_discovery) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Bảng `m03_*` trong schema `layer1_integration`.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer1_integration.m03_audit_events` | 9 | Audit |
| `layer1_integration.m03_candidate_reviews` | 10 | Quyết định duyệt từng tài sản |
| `layer1_integration.m03_command_receipts` | 8 | Idempotency |
| `layer1_integration.m03_discovery_checkpoints` | 9 | Checkpoint tiếp tục |
| `layer1_integration.m03_discovery_page_receipts` | 9 | Biên nhận trang discovery |
| `layer1_integration.m03_discovery_runs` | 16 | Lần chạy discovery |
| `layer1_integration.m03_immutable_artefacts` | 9 | Cấu trúc lớn lưu bất biến |
| `layer1_integration.m03_inbox_receipts` | 10 | Chống xử lý trùng sự kiện |
| `layer1_integration.m03_manifest_candidates` | 12 | Bản đề xuất chờ duyệt |
| `layer1_integration.m03_observed_health` | 9 | Sức khỏe quan sát |
| `layer1_integration.m03_outbox_events` | 11 | Sự kiện chờ gửi |
| `layer1_integration.m03_read_references` | 11 | Reference đọc có hạn |
| `layer1_integration.m03_source_manifests` | 11 | Manifest đã phát hành |
| `layer1_integration.m03_validation_runs` | 15 | Lần chạy validate |
| `layer1_integration.m03_validation_step_results` | 11 | Kết quả từng bước validate |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer1_integration.m03_audit_events`** — **event_id** (UUID), organization_id (String), source_id (UUID), action (String), result (String), metadata_json (JSONB), request_id (UUID), correlation_id (UUID), occurred_at (DateTime)

**`layer1_integration.m03_candidate_reviews`** — **review_id** (UUID), organization_id (String), candidate_id (UUID), asset_id (String), actor_id (String), decision (String), reason (String), decision_version (Integer), correlation_id (UUID), occurred_at (DateTime)

**`layer1_integration.m03_command_receipts`** — **receipt_id** (UUID), organization_id (String), command_kind (String), key (String), request_hash (String), result (JSONB), created_at (DateTime), expires_at (DateTime)

**`layer1_integration.m03_discovery_checkpoints`** — **run_id** (UUID), sequence (Integer), cursor (String), cursor_checksum (String), coverage (JSONB), accepted_pages (Integer), accepted_items (BigInteger), accepted_bytes (BigInteger), updated_at (DateTime)

**`layer1_integration.m03_discovery_page_receipts`** — **receipt_id** (UUID), run_id (UUID), page_id (String), sequence (Integer), fingerprint (String), item_count (Integer), byte_size (Integer), coverage_delta (JSONB), accepted_at (DateTime)

**`layer1_integration.m03_discovery_runs`** — validation_run_id (UUID), **run_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), config_hash (String), adapter_snapshot (JSONB), policy_version (String), budget (JSONB), state (String), attempt (Integer), lease_owner (String), lease_expires_at (DateTime), queued_at (DateTime), completed_at (DateTime), terminal_code (String)

**`layer1_integration.m03_immutable_artefacts`** — **artefact_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), checksum (String), byte_length (BigInteger), serialized_content (Text), retention_state (String), created_at (DateTime)

**`layer1_integration.m03_inbox_receipts`** — **inbox_id** (UUID), producer (String), message_id (UUID), aggregate_id (UUID), aggregate_version (BigInteger), payload_hash (String), status (String), outcome (JSONB), first_seen_at (DateTime), last_seen_at (DateTime)

**`layer1_integration.m03_manifest_candidates`** — **candidate_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), discovery_run_id (UUID), structure (JSONB), fingerprint (String), change_type (String), provenance (JSONB), state (String), decision_version (Integer), created_at (DateTime)

**`layer1_integration.m03_observed_health`** — **observation_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), validation_run_id (UUID), status (String), upstream_revision (BigInteger), observed_at (DateTime), safe_detail (JSONB)

**`layer1_integration.m03_outbox_events`** — **event_id** (UUID), aggregate_id (UUID), aggregate_version (BigInteger), event_type (String), payload (JSONB), state (String), attempts (Integer), lease_owner (String), leased_until (DateTime), next_attempt_at (DateTime), occurred_at (DateTime)

**`layer1_integration.m03_read_references`** — **reference_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), manifest_id (UUID), binding (JSONB), status (String), aggregate_version (BigInteger), issued_at (DateTime), expires_at (DateTime), terminal_reason (String)

**`layer1_integration.m03_source_manifests`** — **manifest_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), candidate_id (UUID), manifest_version (BigInteger), content (JSONB), fingerprint (String), status (String), published_at (DateTime), superseded_at (DateTime)

**`layer1_integration.m03_validation_runs`** — **run_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), config_hash (String), adapter_snapshot (JSONB), policy_version (String), budget (JSONB), state (String), attempt (Integer), lease_owner (String), lease_expires_at (DateTime), queued_at (DateTime), completed_at (DateTime), terminal_code (String)

**`layer1_integration.m03_validation_step_results`** — **step_result_id** (UUID), run_id (UUID), attempt (Integer), step_order (Integer), step_name (String), status (String), evidence (JSONB), evidence_size (Integer), truncated (Boolean), error_code (String), native_error_fingerprint (String)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `SourceType` | `POSTGRESQL`, `MONGODB`, `S3_COMPATIBLE`, `GOOGLE_DRIVE`, `REST_OPENAPI`, `MCP_SERVER` |
| `ObservedHealthStatus` | `UNKNOWN`, `CHECKING`, `HEALTHY`, `DEGRADED`, `UNREACHABLE`, `AUTH_FAILED`, `PERMISSION_DENIED`, `TLS_FAILED`, `MISCONFIGURED`, `RATE_LIMITED` |
| `ValidationRunStatus` | `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `EXPIRED` |
| `DiscoveryRunStatus` | `QUEUED`, `RUNNING`, `SUCCEEDED`, `PARTIAL`, `FAILED`, `CANCELLED`, `EXPIRED` |
| `ValidationStepName` | `CONFIG_SYNTAX`, `SECRET_RESOLUTION`, `DNS_NETWORK`, `TLS_HANDSHAKE`, `AUTHENTICATION`, `AUTHORIZATION`, `PROTOCOL_CAPABILITY` |
| `AssetEligibility` | `ELIGIBLE`, `NEEDS_REVIEW`, `OUT_OF_SCOPE` |
| `AcceptedDataKind` | `NOSQL`, `UNSTRUCTURED_FILE` |
| `CandidateState` | `READY`, `PUBLISHED`, `REJECTED`, `EXPIRED` |
| `ReferenceState` | `ACTIVE`, `REVOKED`, `EXPIRED` |
| `ValidationStep` | `CONFIG_SYNTAX`, `SECRET_RESOLUTION`, `DNS_NETWORK`, `TLS_HANDSHAKE`, `AUTHENTICATION`, `AUTHORIZATION`, `PROTOCOL_CAPABILITY` |
| `RunState` | `QUEUED`, `RUNNING`, `SUCCEEDED`, `PARTIAL`, `FAILED`, `CANCELLED`, `EXPIRED` |
| `ChangeType` | `INITIAL`, `NO_CHANGE`, `CONFIG_ONLY`, `NON_BREAKING`, `BREAKING` |
| `ObservedHealth` | `UNKNOWN`, `CHECKING`, `HEALTHY`, `DEGRADED`, `UNREACHABLE`, `AUTH_FAILED`, `PERMISSION_DENIED`, `TLS_FAILED`, `MISCONFIGURED`, `RATE_LIMITED` |

## 4. Vòng đời và quy tắc chuyển trạng thái

- Run: `QUEUED → RUNNING → SUCCEEDED | PARTIAL | FAILED | CANCELLED | EXPIRED`.
- Candidate: `READY → PUBLISHED | REJECTED | EXPIRED`.
- Reference: `ACTIVE → REVOKED | EXPIRED`.

## 5. Quy tắc toàn vẹn

- Chỉ candidate `READY` và toàn bộ tài sản đủ điều kiện mới phát hành được.
- Manifest đã bị thay thế là bất biến.
- Mỗi trang discovery chỉ được tính một lần (biên nhận + fingerprint).
