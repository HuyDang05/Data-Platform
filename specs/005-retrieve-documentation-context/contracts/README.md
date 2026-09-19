# F004 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): Layer 1 HTTP API **v4** for document indexing and context
  retrieval. Source registry and discovery remain on `/api/v1`–`/api/v3`.
- [operation-task-v2.schema.json](./operation-task-v2.schema.json): reference-only queue
  payload for `index_document`.
- [context-package.schema.json](./context-package.schema.json): versioned handoff to F005.
- F003 [operation-task v1](../../004-discover-rest-mcp-capabilities/contracts/operation-task.schema.json)
  remains the exact schema for `connection_test` and `discovery`. F004 MUST NOT modify it.

## Versioning

HTTP payloads for this feature use:

- `schema_version: "4.0"`;
- producer `data-platform-api`;
- tenant/environment/correlation headers;
- idempotency header for index starts;
- document/asset/run references and checksums;
- safe error codes without raw document text or secrets.

Queue payload v2 stays reference-only. Document bytes, parsed text and embeddings MUST NOT
be added to the task message.

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. validate positive/negative examples for index start, index result, retrieve and
   ContextPackage;
3. assert v1/v2/v3 reviewed artifacts and generated routes remain unchanged;
4. assert task-v1 schema remains byte/shape compatible;
5. reject file content, classification proposal fields and unknown location discriminators;
6. ensure cross-tenant document/asset lookup uses not-found concealment.

## Deliberate Omissions

The contract exposes no endpoint for:

- semantic classification or PII labeling;
- LLM question answering or summarization;
- OpenMetadata publication;
- OCR jobs;
- parser/embedding provider administration;
- registering a new file source or duplicating a Document Asset.

P2 formats (CSV/JSON/YAML/OpenAPI, scanned PDF) have location union members reserved in
ContextPackage but are not accepted by P1 index requests.
