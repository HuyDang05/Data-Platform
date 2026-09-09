# F000 Foundation Contracts

F000 publishes two machine-readable contracts before implementation:

- [openapi.yaml](./openapi.yaml): health, common error, local access context and smoke HTTP API.
- [smoke-task.schema.json](./smoke-task.schema.json): API → Celery worker queue message.

Both use contract version `1.0`. F000 consumers accept exact `1.0`; malformed input,
unknown fields or unsupported versions are rejected before processing. An additive or breaking
change requires updating the reviewed contract, runtime schema and producer/consumer tests in
the same change.

## Producers and consumers

| Contract | Producer | Consumer |
| --- | --- | --- |
| Health/error/build/context | data-platform API | Developer CLI, contract tests, local monitoring |
| Smoke HTTP input/status/result | Developer CLI or contract test / API | API / Developer CLI or test |
| Smoke queue message | data-platform API | data-platform worker |

## Envelope fields

| Field | Health | Error | Smoke HTTP | Queue |
| --- | --- | --- | --- | --- |
| `schema_version` | yes | yes | yes | yes |
| `producer` | yes | yes | yes | yes |
| `environment_id`, `tenant_id` | no: diagnostic scope is the configured runtime | only when safe detail applies | yes | yes |
| `correlation_id` | yes | yes | yes | yes |
| `idempotency_key` | no: read observation | no | request header / stored run | yes |
| timestamp/deadline | observation time | error time | lifecycle times | deadline |
| payload reference/checksum | no payload | no payload | task ID/fingerprint | run ID + checksum |
| source reference/provenance | build identity only | producer/time | build/revision | producer + persisted run |

Secret, bearer token, password, DSN, arbitrary header, raw exception and business data are
forbidden in every contract. Queue payload contains only reference/context/checksum; worker
loads validated synthetic payload from operational PostgreSQL. Producer đặt Celery transport
task ID bằng `task_id` của message để mọi retry/redelivery dùng một execution token ổn định.

## Compatibility verification

Contract tests must:

1. Validate good and bad fixtures against both schemas.
2. Compare FastAPI-generated OpenAPI semantically with `openapi.yaml`.
3. Prove every error path returns `StandardError`.
4. Prove worker rejects malformed/version/context/checksum mismatch before state mutation.
5. Verify correlation ID agrees in response header/body and traverses queue/log/result.

The endpoint paths and schemas below belong only to F000 foundation. They do not reserve or
define Source Registry, discovery, catalog or ProcessingPlan APIs.
