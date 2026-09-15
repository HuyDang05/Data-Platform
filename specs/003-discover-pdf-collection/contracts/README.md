# F002 Layer 1 Contracts

F002 publishes one new shared HTTP contract and reuses one existing queue contract:

- [openapi.yaml](./openapi.yaml): `/api/v2` registry, operation, asset/version/issue surface
  with discriminated PostgreSQL and PDF collection shapes.
- [operation-task.schema.json](./operation-task.schema.json): unchanged Layer 1 operation task
  v1.0 copied for review; it already carries only source/run/version/context references.

F001 [OpenAPI v1](../../002-register-postgresql-source/contracts/openapi.yaml) remains the
authoritative, byte-compatible PostgreSQL-only contract. `/api/v1` list/query MUST filter out
PDF collection sources/assets so strict v1 consumers never receive unknown enum/shape values.

## Producers and consumers

| Contract | Producer | Consumer |
| --- | --- | --- |
| Shared source/config/scope v2 | Data Engineer client | Layer 1 API |
| Run/asset/version/issue v2 | Layer 1 API | Data Engineer/Data Steward; F004 later |
| Operation task v1.0 | Layer 1 API | Layer 1 worker |

## Compatibility and safety

- HTTP path version is v2 and body `schema_version` is exactly `2.0`; closed request/result
  shapes use discriminators instead of ambiguous optional fields.
- v1 and v2 call the same application use cases and catalog; this is not a PDF-only subsystem.
- Queue v1 is not bumped because its wire semantics do not change. It MUST NOT add endpoint,
  bucket, root, source type, credential, metadata payload or issue payload.
- Credential values and signed URLs are forbidden. Tenant derives from authorized context,
  never a trusted body field. Cross-tenant resource lookup returns `NOT_FOUND`.
- Asset/file output exposes canonical relative path and source properties, never an access URL.

## HTTP surface

| Method/path | Purpose |
| --- | --- |
| `POST /api/v2/sources` | Register PostgreSQL or PDF collection + config/scope v1 |
| `GET /api/v2/sources` | List shared tenant sources with optional type filter |
| `GET /api/v2/sources/{source_id}` | Source detail |
| `PUT /api/v2/sources/{source_id}/configuration` | Create matching next config version |
| `PUT /api/v2/sources/{source_id}/scope` | Create matching next scope version |
| `POST /api/v2/sources/{source_id}/connection-tests` | Submit/reuse access-test run |
| `POST /api/v2/sources/{source_id}/discoveries` | Submit/reuse discovery run |
| `GET /api/v2/operation-runs/{run_id}` | Read state/result/error |
| `GET /api/v2/assets` | Filter shared assets by source/type/status/validation |
| `GET /api/v2/assets/{asset_id}` | Current canonical detail + recent issues |
| `GET /api/v2/assets/{asset_id}/versions` | Immutable metadata history/diff |
| `GET /api/v2/asset-issues` | Filter issue by source/run/asset |
