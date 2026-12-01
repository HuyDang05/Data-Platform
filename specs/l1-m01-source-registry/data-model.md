# Mô hình dữ liệu: L1-M01 — Source Registry & Connection Configuration

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m01_source_registry`](../../src/data_platform/layer1_integration/m01_source_registry) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Sáu bảng `m01_*` trong schema `layer1_integration`. Credential **không** nằm trong DB.

## 2. Bảng cơ sở dữ liệu

| Bảng | Số cột | Nội dung |
| --- | --- | --- |
| `layer1_integration.m01_archive_confirmations` | 8 | Token xác nhận lưu trữ (chỉ lưu digest) |
| `layer1_integration.m01_command_receipts` | 11 | Biên nhận idempotency của lệnh |
| `layer1_integration.m01_source_audit_events` | 13 | Nhật ký thao tác |
| `layer1_integration.m01_source_config_versions` | 24 | Các phiên bản cấu hình bất biến |
| `layer1_integration.m01_source_health_projections` | 11 | Sức khỏe quan sát được và kết quả thu hồi reference |
| `layer1_integration.m01_source_outbox_events` | 15 | Sự kiện chờ gửi |
| `layer1_integration.m01_sources` | 15 | Định danh nguồn, vòng đời, phiên bản cấu hình đang phát hành |

### Chi tiết cột

Ký hiệu: **in đậm** là khóa chính, `→` là khóa ngoại.

**`layer1_integration.m01_archive_confirmations`** — **confirmation_id** (UUID), organization_id (String), source_id (UUID), token_digest (String), expires_at (DateTime), issued_by (String), consumed_at (DateTime), consumed_by (String)  
Ràng buộc duy nhất: (token_digest)

**`layer1_integration.m01_command_receipts`** — **receipt_id** (UUID), organization_id (String), command_kind (String), idempotency_key (String), request_hash (String), response_status (Integer), response_body (JSONB), result_etag (String), result_location (String), created_at (DateTime), expires_at (DateTime)  
Ràng buộc duy nhất: (organization_id,command_kind,idempotency_key)

**`layer1_integration.m01_source_audit_events`** — **event_id** (UUID), organization_id (String), source_id (UUID), principal_id (String), action (String), result (String), before_hash (String), after_hash (String), reason (String), safe_metadata (JSONB), request_id (UUID), correlation_id (UUID), occurred_at (DateTime)

**`layer1_integration.m01_source_config_versions`** — **config_version_id** (UUID), source_id (UUID) → m01_sources.source_id, organization_id (String), version_no (Integer), status (String), source_type (String), endpoint (JSONB), scope (JSONB), credential_ref_id (UUID), credential_type (String), credential_revision (String), tls_profile_ref (String), adapter_pin (JSONB), discovery_policy (JSONB), canonical_hash (String), change_summary (String), created_by (String), created_at (DateTime), validated_at (DateTime), published_at (DateTime), superseded_at (DateTime), rejected_at (DateTime), validation_fact_id (UUID), discovery_fact_id (UUID)  
Ràng buộc duy nhất: (organization_id,source_id,version_no)

**`layer1_integration.m01_source_health_projections`** — **source_id** (UUID), organization_id (String), observed_health (String), upstream_revision (String), observed_at (DateTime), received_at (DateTime), revoke_outcome_id (UUID), revoke_intent_id (UUID), revoke_status (String), revoke_correlation_id (UUID), revoke_occurred_at (DateTime)

**`layer1_integration.m01_source_outbox_events`** — **event_id** (UUID), organization_id (String), source_id (UUID), config_version_id (UUID), event_type (String), schema_version (String), payload (JSONB), request_id (UUID), correlation_id (UUID), causation_id (UUID), occurred_at (DateTime), delivery_state (String), attempts (Integer), leased_until (DateTime), next_attempt_at (DateTime)

**`layer1_integration.m01_sources`** — **source_id** (UUID), organization_id (String), source_key (String), display_name (String), source_type (String), source_kind (String), technical_owner_id (String), business_owner_id (String), lifecycle (String), published_config_version_id (UUID), row_version (BigInteger), created_at (DateTime), updated_at (DateTime), disabled_at (DateTime), archived_at (DateTime)  
Ràng buộc duy nhất: (organization_id,source_key)

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `AdapterDescriptorStatus` | `ENABLED`, `DEPRECATED`, `DISABLED` |
| `SourceType` | `POSTGRESQL`, `MONGODB`, `S3_COMPATIBLE`, `GOOGLE_DRIVE`, `REST_OPENAPI`, `MCP_SERVER` |
| `SourceKind` | `RELATIONAL_DATABASE`, `DOCUMENT_DATABASE`, `OBJECT_FILE_STORAGE`, `API`, `AGENT_PROTOCOL` |
| `SourceLifecycle` | `DRAFT`, `ACTIVE`, `DISABLED`, `ARCHIVED` |
| `ConfigLifecycle` | `DRAFT`, `VALIDATED`, `PUBLISHED`, `SUPERSEDED`, `REJECTED` |
| `CredentialType` | `NONE`, `USERNAME_PASSWORD`, `X509_CLIENT_CERT`, `ACCESS_KEY_SECRET`, `TEMPORARY_SESSION`, `OAUTH2_REFRESH_TOKEN`, `SERVICE_ACCOUNT`, `API_KEY_HEADER`, `API_KEY_QUERY`, `HTTP_BASIC`, `BEARER_TOKEN`, `OAUTH2_CLIENT_CREDENTIALS`, `OAUTH2` |
| `TlsMode` | `REQUIRE`, `VERIFY_FULL`, `VERIFY_CA`, `DISABLED_LOCAL_ONLY` |
| `AllowedAction` | `READ`, `UPDATE_METADATA`, `CREATE_CONFIG`, `PUBLISH`, `DISABLE`, `ARCHIVE` |
| `ObservedHealth` | `HEALTHY`, `DEGRADED`, `UNREACHABLE`, `UNKNOWN` |

## 4. Vòng đời và quy tắc chuyển trạng thái

- Nguồn: `DRAFT → ACTIVE → DISABLED → ARCHIVED`.
- Cấu hình: `DRAFT → VALIDATED → PUBLISHED → SUPERSEDED`, hoặc `REJECTED`. Chỉ `DRAFT` được validate.

## 5. Quy tắc toàn vẹn

- `(organization_id, source_key)` duy nhất.
- `(organization_id, source_id, version_no)` duy nhất; phiên bản đã phát hành không bị sửa.
- Token xác nhận lưu trữ chỉ lưu digest và chỉ dùng một lần.
