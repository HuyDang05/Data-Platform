# F007 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): Layer 1 HTTP API **v7** for catalog publication and
  ProcessingPlan handoff. Review remains on `/api/v6`. Classification on `/api/v5`.
- [catalog-publication-task.schema.json](./catalog-publication-task.schema.json): Celery
  payload `schema_version` `7.0`, operation `catalog_publish`, publication_id only.
- [processing-plan.schema.json](./processing-plan.schema.json): `ProcessingPlan v1`
  (`schema_version` `1.0`) — unique Layer 2 contract (D-08).
- [publication-events.schema.json](./publication-events.schema.json):
  `catalog.publication_succeeded`, `catalog.publication_failed`,
  `layer1.asset.published`.
- F006 [publish-eligibility](../../007-hitl-review-enrichment/contracts/publish-eligibility.schema.json)
  is an **input**. F007 MUST re-check eligibility and MUST NOT treat it as catalog success.
- Task v1/v2/v3 remain exact. F007 MUST NOT add `catalog_publish` onto those schemas.

## Versioning

HTTP payloads for this feature use:

- `schema_version: "7.0"` on publication API objects;
- ProcessingPlan and `layer1.asset.published` inner `schema_version: "1.0"`;
- producer `data-platform-api`;
- tenant/environment/correlation headers;
- `X-Actor-ID` matched to publisher directory;
- `Idempotency-Key` on publish and retry;
- optional `If-Match` expected asset version;
- UTC timestamps;
- redacted error codes (no secrets, no upstream bodies).

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. validate positive/negative examples for publish enqueue, status, retry, plan, events, task;
3. assert v1–v6 reviewed artifacts and generated routes remain unchanged;
4. assert task-v1/v2/v3 remain shape compatible;
5. reject ProcessingPlan / events / projection examples that contain password, token, api_key,
   bearer, or secret_ref usable as credential;
6. reject `layer1.asset.published` without catalog_ref and processing_plan_id;
7. reject publish request without `asset_version`;
8. ensure cross-tenant publication GET uses not-found concealment.

## Deliberate Omissions

The contract exposes no endpoint for:

- HITL decide (F006);
- semantic classification (F005);
- OpenMetadata admin UI;
- executing ProcessingPlan / Layer 2 extraction;
- MCP tool invoke or REST business call;
- full reconciliation job control (P2);
- glossary CRUD;
- hard-delete catalog entity.
