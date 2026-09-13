# F001 Layer 1 Contracts

F001 publishes two reviewed contracts before implementation:

- [openapi.yaml](./openapi.yaml): source registration/versioning, operation submission/status,
  asset query and metadata-version history.
- [operation-task.schema.json](./operation-task.schema.json): API → Layer 1 worker reference-only
  task for connection test or discovery.

Both use exact contract version `1.0`; request/message objects reject unknown fields.
Implementation must semantic-compare generated OpenAPI and validate producer/consumer message
examples without weakening F000 contract checks.

## Producers and consumers

| Contract | Producer | Consumer |
| --- | --- | --- |
| Source/config/scope HTTP | Data Engineer client | Layer 1 API |
| Run/asset/version HTTP | Layer 1 API | Data Engineer client / later contract consumer |
| Operation task | Layer 1 API | Layer 1 worker |

## Envelope and safety

- HTTP uses F000 local bearer access plus `X-Environment-ID`, `X-Tenant-ID` and optional
  `X-Correlation-ID`; tenant comes from authorized context, never a trusted body field.
- `Idempotency-Key` is required for connection-test/discovery submit.
- Task includes only run/source references, pinned versions, context, checksum and timestamps.
- Password, token, resolved credential, DSN, host/database config, scope rules and metadata
  payload are forbidden from the task.
- `credential_ref` may appear only in authorized source configuration output; its resolved
  value never appears.
- Cross-tenant resource lookup returns `NOT_FOUND` without confirming existence.

## HTTP surface

| Method/path | Purpose |
| --- | --- |
| `POST /api/v1/sources` | Register source + config/scope v1 |
| `GET /api/v1/sources` | List tenant sources |
| `GET /api/v1/sources/{source_id}` | Source detail |
| `PUT /api/v1/sources/{source_id}/configuration` | Create next config version |
| `PUT /api/v1/sources/{source_id}/scope` | Create next scope version |
| `POST /api/v1/sources/{source_id}/connection-tests` | Submit/reuse connection-test run |
| `POST /api/v1/sources/{source_id}/discoveries` | Submit/reuse discovery run |
| `GET /api/v1/operation-runs/{run_id}` | Read run state/result/error |
| `GET /api/v1/assets` | Filter tenant assets by source/type/status |
| `GET /api/v1/assets/{asset_id}` | Current canonical detail |
| `GET /api/v1/assets/{asset_id}/versions` | Immutable version history with diff |

`201` creates source/version; `202` creates a run; `200` returns query or reused/active run;
`409` distinguishes source/state conflict from idempotency-key reuse with different input.

