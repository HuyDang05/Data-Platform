# F003 Acceptance Report

**Executed**: 2026-09-18  
**Feature**: F003 — Discover REST API and MCP Capabilities  
**Source revision**: `093f92ab6528f341f09a83948b19e507a56c1c3f`

## Result

PASS for the Phase 8 polish and acceptance gate.

- Reviewed contracts: 14 F003 operations, 70 schemas, 193 local references, one valid
  operation-task example inherited from the authoritative F001 v1.0 contract.
- Compatibility: queue schema v1.0 unchanged; F001 `/api/v1` and F002 `/api/v2` remain
  version-isolated from `/api/v3`.
- Full non-E2E suite: 477 passed, 16 environment-specific tests skipped, 10 E2E tests
  deselected, 85.91% branch-aware coverage (minimum 85%).
- F003 E2E: 7/7 passed for REST discovery, MCP discovery, tool policy, drift/missing, and
  run/query/cancel flows.
- Independent REST and MCP demos both passed from verified gold fixtures.
- Static gates: frozen lock, Ruff lint/format, mypy (286 files), architecture checks,
  secrets, compose configuration, and contract verification passed.
- Migration head: `f003_0003`.

## Expected versus actual

- REST fixture v1 expected 5 included operations and 0 business-operation requests; actual
  5 included operations and 0 business-operation requests. Manifest SHA-256 expected and
  actual: `a9dfff0b2a7aae0d923757b05946892e3e943bdbfc0767470afce906538a0a43`.
- REST fixture v2 expected OpenAPI 3.1.1 and 0 business-operation requests; actual profile
  `3.1.1`, document SHA-256
  `b30e6ba5211a64dd37a2bc95927dbc3cb01df45e771ce9d757b5aa7647cf5b69`, business requests 0.
- MCP fixture v1 expected 2 resources, 4 tools, and all forbidden-method counters at 0;
  actual resources 2, tools 4, forbidden counts all 0. Manifest SHA-256 expected and
  actual: `cbc6bfe9e31c079477ec7d7af6eecf64cc4454d328383f091cfbd60ccea93154`.
- MCP fixture v2 expected schema/policy drift plus 0 forbidden calls; actual drift on
  `search_customer` (`SCHEMA_CHANGED`) and `docs://returns-policy` (`METADATA_CHANGED`),
  forbidden calls 0. Manifest SHA-256 expected and actual:
  `01a5e6f6f24012d62aebb3efff91ba95371cfe876511b31e18be180bf4cab220`.
- Expected F003 queue compatibility: unchanged v1.0; actual: unchanged.
- Expected metadata-only discovery: REST business-operation requests 0; MCP resource
  reads/tool invocations 0; actual demo and fixture reports match.
- Expected acceptance stages: register, test, discover, query for each independent flow;
  actual: both REST and MCP demos completed those stages.

## Evidence

- `artifacts/f000/junit-quality.xml`
- `artifacts/f003/junit-verify-f003-rest-e2e.xml`
- `artifacts/f003/junit-verify-f003-mcp-e2e.xml`
- REST demo verification run ID: `506e5a61-e5e6-4252-b220-0da399a9514e`
- MCP demo verification run ID: `5a04b9a1-b9a4-43fa-b80a-57583c62da86`

## Environment note

The local Docker API was not required for the gold-fixture demos; they run against pinned
synthetic OpenAPI and MCP fixtures. Sixteen quality-suite tests remain skipped under the
repository skip policy (Docker-gated F000/F002 integration plus one POSIX-only permission
test on Windows). No credentials, live business payloads, resource contents, or tool
invocation results are included in this report.
