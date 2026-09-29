# F009 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): Layer 2 HTTP **v1** — GET run status (additive optional
  fields) and GET quality-report summary. Không POST create-run. Feature ID F009 không
  đổi path thành `/api/v9`.
- [layer2-structured-processing-task.schema.json](./layer2-structured-processing-task.schema.json):
  Celery envelope `Layer2StructuredProcessingTaskV1` schema `1.0`, reference-only.
- [normalized-customer-record.schema.json](./normalized-customer-record.schema.json):
  `NormalizedCustomerRecordV1` trên artifact NDJSON.
- [structured-processing-manifest.schema.json](./structured-processing-manifest.schema.json):
  `StructuredProcessingManifestV1`.
- [layer2-structured-processing-completed.schema.json](./layer2-structured-processing-completed.schema.json):
  event `layer2.structured_processing.completed` schema `1.0`.
- [quality-report.schema.json](./quality-report.schema.json): quality document trên object
  store + subset HTTP.

F008 [layer2-intake-task.schema.json](../../009-layer2-intake-bootstrap/contracts/layer2-intake-task.schema.json)
không đổi. F007 event/plan producer không đổi.

## Versioning

- Structured task `schema_version`: `1.0`
- HTTP run status `schema_version`: `1.0` (optional F009 fields)
- Completed event `schema_version`: `1.0`
- Normalized record / manifest: `1.0`
- `producer`: `data-platform-api`
- Headers: giống F008 (`Authorization`, `X-Environment-ID`, `X-Tenant-ID`, `X-Actor-ID`,
  optional `X-Correlation-ID`)

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. reject structured tasks with extra properties, SQL, credentials, records, or full plan;
3. reject completed events embedding normalized records;
4. assert GET cross-tenant concealment;
5. assert `/api/v1` Layer 1 sources and `/api/v7` unchanged;
6. assert F008 intake task schema still valid;
7. assert run status required F008 fields still present.

## Deliberate Omissions

No contract for: entity resolution, Layer 3, Kafka, POST runs, F007 mutation, LLM,
arbitrary SQL, Polars DataFrame.
