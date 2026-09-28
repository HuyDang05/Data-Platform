# F008 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): Layer 2 HTTP **status** API
  `GET /api/v1/layer2/runs/{run_id}`. Không POST create-run P1. Layer 1 `/api/v1`
  sources không đổi.
- [layer1-asset-published.schema.json](./layer1-asset-published.schema.json):
  **consumer copy** of F007 `layer1.asset.published` schema `1.0`. `additionalProperties:
  false`. MUST stay field-identical to
  `specs/008-publish-catalog-handoff/contracts/publication-events.schema.json`
  `$defs.assetPublished`.
- [processing-plan-view.schema.json](./processing-plan-view.schema.json): consumer of
  **runtime** `ProcessingPlanView` (not the optional-field superset in F007 JSON Schema
  if those fields are absent on HTTP). extraProperties false.
- [layer2-intake-task.schema.json](./layer2-intake-task.schema.json): Celery envelope
  `schema_version` `1.0`, operation `intake_published_asset`, embeds the public event
  object only (no secrets, no plan body).

F007 [processing-plan.schema.json](../../008-publish-catalog-handoff/contracts/processing-plan.schema.json)
and [publication-events.schema.json](../../008-publish-catalog-handoff/contracts/publication-events.schema.json)
remain **producer** artifacts. F008 MUST NOT add `plan_fingerprint` to the event.

## Versioning

- Event inner `schema_version`: `1.0`
- ProcessingPlan `schema_version`: `1.0`
- Run status HTTP `schema_version`: `1.0`
- Intake task envelope `schema_version`: `1.0`
- producer on inbound event: `data-platform-api`
- Headers: `Authorization`, `X-Environment-ID`, `X-Tenant-ID`, `X-Actor-ID`,
  optional `X-Correlation-ID`
- UTC timestamps
- Redacted `error_code` (Layer 2 catalog in spec)

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. assert F008 published-event schema equals F007 `assetPublished`;
3. reject event examples with extra properties or `plan_fingerprint`;
4. reject plan views with naive `created_at` or secret keys;
5. validate intake task is reference-sized (event only);
6. assert GET cross-tenant uses not-found concealment;
7. assert `/api/v1` Layer 1 source paths and `/api/v7` unchanged;
8. producer–consumer tests: F007 fixture event validates against F008 consumer schema.

## Deliberate Omissions

No contract for:

- extraction execution;
- POST `/api/v1/layer2/runs`;
- Kafka topics;
- ProcessingPlan mutation;
- MCP/REST/source credentials;
- Layer 3 handoff.
