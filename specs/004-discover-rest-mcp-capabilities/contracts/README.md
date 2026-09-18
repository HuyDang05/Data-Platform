# F003 Contract Decisions

## Artifacts

- [openapi.yaml](./openapi.yaml): reviewed Layer 1 shared HTTP API v3 contract for PostgreSQL,
  PDF collection, REST/OpenAPI and MCP sources.
- [operation-task.schema.json](./operation-task.schema.json): unchanged reference-only
  `Layer1OperationTaskV1` copied from F002 for exact compatibility verification.

## Versioning

`/api/v1` and `/api/v2` remain governed by prior reviewed contracts and must not change.
F003 uses `/api/v3` because v2 source types, asset types, run states and discovery-result
schemas are closed. v3 is a shared multi-source contract, not a REST/MCP-specific API.

HTTP payloads use:

- `schema_version: "3.0"`;
- producer identity;
- tenant/environment/correlation headers;
- idempotency header for operation starts;
- source/run/raw-metadata provenance references;
- safe error codes without upstream raw payload or credential.

Queue payload stays at `1.0` because it already carries only IDs, versions, checksums and
deadlines. Source type, endpoint, OpenAPI bytes, MCP configuration, credential and capability
metadata must never be added to the task message.

## Compatibility Requirements

Contract verification must:

1. semantic-validate this OpenAPI 3.1.1 document;
2. validate positive and negative examples for REST/MCP source, run and asset unions;
3. assert v1/v2 reviewed artifacts and generated routes remain unchanged;
4. assert task-v1 schema and representative serialized message remain byte/shape compatible;
5. reject unknown source/asset/config/scope/metadata discriminators;
6. reject plaintext credential fields and invocation/resource-content fields;
7. ensure every cross-tenant lookup uses the existing not-found concealment behavior.

## Deliberate Omissions

The contract exposes no endpoint for:

- calling a REST business operation;
- reading/subscribing to an MCP resource;
- expanding an MCP prompt;
- invoking an MCP tool;
- approving a tool invocation.

`READ_ONLY_ALLOWED` is catalog metadata only and creates no execution capability.
