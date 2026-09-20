# F005 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): Layer 1 HTTP API **v5** for semantic classification.
  Index/retrieve remain on `/api/v4`. Source registry/discovery remain on `/api/v1`–`/api/v3`.
- [operation-task-v3.schema.json](./operation-task-v3.schema.json): reference-only queue
  payload for `classify_asset`.
- [annotation-proposal.schema.json](./annotation-proposal.schema.json): versioned handoff to
  F006 (proposal + claims + route). Not a verified annotation.
- F004 [task v2](../../005-retrieve-documentation-context/contracts/operation-task-v2.schema.json)
  and F003 [task v1](../../004-discover-rest-mcp-capabilities/contracts/operation-task.schema.json)
  remain exact. F005 MUST NOT modify them.
- F004 [ContextPackage](../../005-retrieve-documentation-context/contracts/context-package.schema.json)
  is an **input** contract. F005 MUST NOT add classification fields to it.

## Versioning

HTTP payloads for this feature use:

- `schema_version: "5.0"`;
- producer `data-platform-api`;
- tenant/environment/correlation headers;
- idempotency header for classify starts;
- asset/run/context references and checksums;
- safe error codes without secrets, raw samples, or full document chunks.

Queue payload v3 stays reference-only. Samples, ContextPackage bodies, prompts and glossary
full snapshots MUST NOT be added to the task message.

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. validate positive/negative examples for classify start, run, proposal, and task v3;
3. assert v1/v2/v3/v4 reviewed artifacts and generated routes remain unchanged;
4. assert task-v1 and task-v2 remain byte/shape compatible;
5. reject `verification_status: VERIFIED` on F005-produced claims;
6. reject tool/MCP/REST invocation fields on LLM stage metadata;
7. ensure cross-tenant asset lookup uses not-found concealment.

## Deliberate Omissions

The contract exposes no endpoint for:

- human approve/edit/reject or ReviewTask (F006);
- glossary CRUD or term creation;
- document parse/index/retrieve (F004);
- OpenMetadata publication;
- MCP tool or REST business invocation;
- provider/model administration UI.
