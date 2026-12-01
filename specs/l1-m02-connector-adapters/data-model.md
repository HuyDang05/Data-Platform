# Mô hình dữ liệu: L1-M02 — Connector & Protocol Adapters

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/data_platform/layer1_integration/m02_connector_adapters`](../../src/data_platform/layer1_integration/m02_connector_adapters) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Tổng quan

Module không sở hữu bảng; trạng thái bền vững nằm ở L1-M01 và L1-M03.

## 2. Bảng cơ sở dữ liệu

Module không sở hữu bảng cơ sở dữ liệu.

## 3. Kiểu liệt kê và trạng thái

| Kiểu | Giá trị |
| --- | --- |
| `ProjectScope` | `THESIS_CORE`, `CATALOG_ONLY` |
| `RuntimeStatus` | `NOT_IMPLEMENTED`, `BETA`, `DISABLED`, `AVAILABLE` |
| `AcceptedDataKind` | `NOSQL`, `UNSTRUCTURED_FILE` |
| `AllowedAction` | `VIEW`, `CREATE_SOURCE`, `VALIDATE`, `DISCOVER`, `PUBLISH` |
| `AssetEligibility` | `ELIGIBLE`, `NEEDS_REVIEW`, `OUT_OF_SCOPE` |
| `ConnectorKey` | `mongodb`, `dynamodb`, `cassandra`, `s3-compatible`, `google-drive`, `sharepoint`, `postgresql`, `mysql`, `snowflake`, `bigquery`, `kafka`, `salesforce`, `rest-api`, `tableau`, `power-bi` |
| `SourceType` | `POSTGRESQL`, `MONGODB`, `S3_COMPATIBLE`, `GOOGLE_DRIVE`, `REST_OPENAPI`, `MCP_SERVER` |
| `CompatibilityDecision` | `COMPATIBLE`, `DEPRECATED`, `INCOMPATIBLE` |
| `CompatibilityDimensionName` | `SOURCE_TYPE`, `ADAPTER_IDENTITY`, `CONFIG_SCHEMA`, `MANIFEST_SCHEMA`, `PROTOCOL`, `RUNTIME`, `STATUS`, `CAPABILITY` |
| `AdapterStatus` | `ENABLED`, `DEPRECATED`, `DISABLED` |
| `AdapterCapability` | `VALIDATE_CONNECTION`, `DISCOVER_STRUCTURE`, `READ_RECORDS`, `READ_OBJECT_BYTES`, `READ_API_OPERATION`, `READ_MCP_RESOURCE`, `CALL_MCP_TOOL` |
| `DescriptorOperation` | `SELECT_FOR_NEW_CONFIG`, `GET_EXACT` |
| `TechnicalItemKind` | `DATABASE`, `DRIVE`, `FOLDER`, `RELATION`, `COLUMN`, `CONSTRAINT`, `INDEX`, `COLLECTION`, `VIEW`, `OBJECT`, `FILE`, `API_OPERATION`, `API_SCHEMA`, `MCP_RESOURCE`, `MCP_TOOL`, `MCP_PROMPT` |
| `ErrorCategory` | `CONFIG`, `DNS`, `NETWORK`, `TIMEOUT`, `TLS`, `AUTHENTICATION`, `AUTHORIZATION`, `RATE_LIMIT`, `PROTOCOL`, `UNSUPPORTED`, `RESOURCE_LIMIT`, `INTERNAL`, `CANCELLED` |
| `ReaderCapability` | `READ_RECORDS`, `READ_OBJECT_BYTES`, `READ_API_OPERATION`, `READ_MCP_RESOURCE`, `CALL_MCP_TOOL` |
| `ReferenceStatus` | `ACTIVE`, `REVOKED`, `EXPIRED` |
| `Availability` | `AVAILABLE`, `UNAVAILABLE`, `UNSUPPORTED` |
| `ValidationOutcome` | `SUCCEEDED`, `FAILED`, `CANCELLED` |
| `ValidationOperation` | `VALIDATE_CONFIG`, `VALIDATE_CONNECTION` |
| `NativeCategory` | `NOSQL_DATABASE`, `OBJECT_STORAGE`, `COLLABORATIVE_FILE_STORAGE`, `ENTERPRISE_DOCUMENT_STORAGE`, `RELATIONAL_DATABASE`, `CLOUD_DATA_WAREHOUSE`, `STREAMING_MESSAGING`, `SAAS_CRM`, `API`, `BI_DASHBOARD` |
| `DataKind` | `NOSQL`, `UNSTRUCTURED_FILE` |
| `ConnectorAction` | `VIEW`, `CREATE_SOURCE`, `VALIDATE`, `DISCOVER`, `PUBLISH` |
| `ReaderState` | `OPEN`, `CLOSED` |

## 4. Quy tắc toàn vẹn

- Connector chỉ có hành động thay đổi khi runtime `AVAILABLE`.
- Connector `CATALOG_ONLY` không nhận loại dữ liệu nào.
- Trang đọc không vượt giới hạn bản ghi/byte đã khai báo.
