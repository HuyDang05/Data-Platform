# F006 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): Layer 1 HTTP API **v6** for HITL review. Classification
  remains on `/api/v5`. Index/retrieve on `/api/v4`. Registry/discovery on `/api/v1`–`/api/v3`.
- [review-events.schema.json](./review-events.schema.json): outbox events `review.created`,
  `review.claimed`, `review.reassigned`, `review.context_requested`, `review.decided`.
- [publish-eligibility.schema.json](./publish-eligibility.schema.json): command/event for
  F007. Not catalog publication.
- [verified-annotation.schema.json](./verified-annotation.schema.json): human-verified
  metadata produced only from a valid ReviewDecision.
- F005 [AnnotationProposal](../../006-semantic-metadata-classification/contracts/annotation-proposal.schema.json)
  is an **input** contract. F006 MUST NOT add review fields or set `VERIFIED` on proposal
  claims.
- Task v1/v2/v3 remain exact. F006 MUST NOT add `review_*` operations to the queue schemas.

## Versioning

HTTP payloads for this feature use:

- `schema_version: "6.0"`;
- producer `data-platform-api`;
- tenant/environment/correlation headers;
- `X-Actor-ID` for reviewer identity on v6;
- `Idempotency-Key` on task ingest and decide;
- `If-Match` integer task version on claim/reassign/decide;
- UTC timestamps;
- safe error codes (no secrets, no raw restricted excerpts in error details).

Outbox payloads stay reference-only: IDs, versions, fingerprints, enums — not evidence
bodies or proposal claim text dumps beyond short controlled values.

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. validate positive/negative examples for queue, package, claim, decide, events;
3. assert v1–v5 reviewed artifacts and generated routes remain unchanged;
4. assert task-v1/v2/v3 remain shape compatible;
5. reject F006 writing `verification_status: VERIFIED` onto AnnotationProposal records;
6. reject endpoints that call OpenMetadata or create ProcessingPlan;
7. ensure cross-tenant task lookup uses not-found concealment on GET;
8. require reason on APPROVE_WITH_EDITS, REJECT, REQUEST_MORE_CONTEXT, REASSIGN.

## Deliberate Omissions

The contract exposes no endpoint for:

- semantic classification start (F005);
- document parse/index/retrieve (F004);
- glossary CRUD;
- OpenMetadata publication or ProcessingPlan (F007);
- SLA admin UI, overdue worker control, or notification channels;
- maker-checker second-vote UI (schema still has `required_approval_count` and votes).
