# Traceability — L2-M02 Database, API & MCP Ingestion

**Status**: Implemented and locally verified; live acceptance blockers remain  
**Date**: 2026-10-27

Paths and tests below are implemented verification owners. A protocol fixture, local content
adapter or DRAFT schema cannot promote CP-L2-01. Live Atlas, PostgreSQL and real transport remain
blocking evidence.

## Business requirements

| Requirement | Design owner | Planned verification | Gate |
| --- | --- | --- | --- |
| L2-M02-BR01 | command intake/session | command target/version/fence matrix | CP-L2-01 |
| L2-M02-BR02 | binding validator | tenant/source/config/manifest/reference/asset/pin negatives | CP-L2-01 |
| L2-M02-BR03 | current authorization | capability/expiry/revoke before and between pages | L1 bridge/CP-L2-01 |
| L2-M02-BR04 | published-scope validator | exact collection plus substitution denial | Atlas/CP-L2-01 |
| L2-M02-BR05 | infrastructure credential boundary | adapter pin and raw-secret canaries | security/CP-L2-01 |
| L2-M02-BR06 | Layer 1 reader port | import/SQL architecture scan and producer fixture | architecture |
| L2-M02-BR07 | keyset ordering | multi-page `_id` golden traversal | L1 bridge/Atlas |
| L2-M02-BR08 | resource policy | count/raw/canonical byte boundary matrix | performance |
| L2-M02-BR09 | empty-filter/full-projection policy | query-shape and injection negatives | L1 bridge/Atlas |
| L2-M02-BR10 | bound cursor/checkpoint | stale/corrupt/cross-binding cursor matrix | CP-L2-01 |
| L2-M02-BR11 | batch/read observation | identity, provider time and provenance fixtures | CP-L2-01 |
| L2-M02-BR12 | typed `_id` | supported/missing/mixed/unsupported `_id` vectors | contract/domain |
| L2-M02-BR13 | BSON codec | complete supported-type round-trip vectors | domain |
| L2-M02-BR14 | unsupported BSON | Code/deprecated/malformed/duplicate-key failures | domain/e2e |
| L2-M02-BR15 | raw preservation | golden source/envelope round-trip equality | CP-L2-01 |
| L2-M02-BR16 | record checksum | key-order/type/value/binding golden vectors | domain |
| L2-M02-BR17 | record identity | `_id`/binding collision and source-mutation tests | domain/integration |
| L2-M02-BR18 | durable dedupe | 100 command/batch redeliveries | recovery/CP-L2-01 |
| L2-M02-BR19 | checkpoint atomicity | five-boundary crash matrix | persistence/recovery |
| L2-M02-BR20 | immutable run binding | new-manifest/provider-mutation conflict cases | CP-L2-01 |
| L2-M02-BR21 | between-page revocation | live authorization call-count/revoke test | L1 bridge/Atlas |
| L2-M02-BR22 | schema drift | four drift classes with raw equality | domain/e2e |
| L2-M02-BR23 | failure classification | timeout/permission/cursor/source/size/BSON/partial matrix | integration |
| L2-M02-BR24 | M02 output ownership | reader fixture plus no-Layer3 architecture assertion | architecture/CP-L2-01 |

## Non-functional requirements

| Requirement | Design owner | Planned verification | Gate |
| --- | --- | --- | --- |
| L2-M02-NFR01 | tenant-first contracts/repositories | cross-organization ingress/read/status/checkpoint matrix | security |
| L2-M02-NFR02 | redacted surfaces | raw-document canaries across SQL/broker/log/audit/metrics/errors | security |
| L2-M02-NFR03 | credential resolution | secret/URI scan and infrastructure-only import test | security/architecture |
| L2-M02-NFR04 | semantic identities/receipts | redelivery and lost-ack fault matrix | recovery |
| L2-M02-NFR05 | staged content + SQL visibility | crash/rollback/orphan/visibility tests | integration |
| L2-M02-NFR06 | two-dimensional limits | 500/1000 records and byte boundary tests | performance |
| L2-M02-NFR07 | batch outcome budget | repeated local and Atlas p99 report | performance/Atlas |
| L2-M02-NFR08 | audit lineage | correlation/fence/source/version completeness | evidence |
| L2-M02-NFR09 | port-driven domain | deterministic tests without Atlas plus live separate suite | architecture/Atlas |
| L2-M02-NFR10 | contract drift | runtime/schema/example/shared-fixture parity | contract |

## Acceptance requirements

| Requirement | Primary planned test/evidence | Gate |
| --- | --- | --- |
| L2-M02-AC01 | exact published collection and substitution denial | Atlas |
| L2-M02-AC02 | full binding/capability negative matrix | contract/integration |
| L2-M02-AC03 | open/resume/between-page expiry/revoke | L1 bridge/Atlas |
| L2-M02-AC04 | supported BSON round-trip golden corpus | domain |
| L2-M02-AC05 | checksum key-order/type/value vectors | domain |
| L2-M02-AC06 | complete provenance-chain lookup | integration |
| L2-M02-AC07 | 100 redeliveries, one receipt/checkpoint/effect | recovery |
| L2-M02-AC08 | before/after stage/SQL/publish/ack crash matrix | recovery |
| L2-M02-AC09 | stale/foreign cursor no-silent-restart | integration |
| L2-M02-AC10 | active-run manifest/policy immutability | e2e |
| L2-M02-AC11 | four drift classes, unchanged raw values | domain/e2e |
| L2-M02-AC12 | all seven failure classes and partial-page behavior | integration/e2e |
| L2-M02-AC13 | raw/secret/URI leakage canaries | security |
| L2-M02-AC14 | no SDK/framework/internal imports in domain/application | architecture |
| L2-M02-AC15 | no Layer 3 write; reference-only M01 status | architecture/contract |

## Contract traceability

| Contract | Producer | Consumer | Fixture target | Planned maturity |
| --- | --- | --- | --- | --- |
| converged Layer 1 structured batch/read | L1-M02 owner | L2-M02 | exact scope/keyset/revoke/BSON page | owner-versioned prerequisite |
| `ProcessingStepCommandV1` | L2-M01 | L2-M02 | MongoDB command plus checkpoint recovery | DRAFT shared fixture |
| `RawEnvelopeV1` | L2-M02 | L2-M04 reader | all BSON types and gold CRM records | DRAFT |
| `RawEnvelopeBatchReferenceV1` | L2-M02 | M01/M04 | reference/checksum/provenance only | DRAFT |
| `RawEnvelopeBatchReadRequestV1` / reader port | L2-M02 | L2-M04 | authorized committed-batch read | DRAFT |
| `IngestionCheckpointV1` | L2-M02 | M01/M02 recovery | monotonic bound cursor chain | DRAFT |
| `SchemaDriftObservationV1` | L2-M02 | evidence/review consumers | four drift classes, no raw values | DRAFT |
| `ProcessingStepStatusV1` | L2-M02 | L2-M01 | checkpoint/artifact/evidence refs only | DRAFT shared fixture |

## Implementation result

- Public contracts: `src/data_platform/layer2/database_api_mcp_ingestion/public/v1` with schema/example drift
  checks in `scripts/verify_contracts.py`.
- Domain/application: lossless tagged BSON, bound identities/checkpoints, drift observation,
  transactional command dedupe and one-page ingestion under
  `src/data_platform/layer2/database_api_mcp_ingestion`.
- Owner boundary: Layer 1 structured-reader v2 and current authorization in
  `src/data_platform/layer1/connector_adapters/infrastructure`.
- Persistence/content/transport: M02-owned SQL metadata/revision, replaceable local content store,
  reference-only status outbox and bounded recovery scanners.
- Verification: contract/unit/integration/e2e/security/performance suites under
  `tests/layer2/**/database_api_mcp_ingestion`, plus M01 checkpoint recovery and architecture checks.

Local tests prove the implemented paths but do not substitute for the live gates named below.

## Evidence

- `integration/layer2/evidence/cp-l2-01-m02-nosql-ingestion-<date>.md`
- Layer 1 contract registry/ADR/evidence update for the structured-reader convergence.
- M01 evidence addendum for checkpoint-bearing recovery commands.
- `integration/layer2/contract-registry.md`, `dependency-graph.md`, `traceability.md` and
  `checkpoints.md` updated last from actual results.

CP-L2-01 remains `IN PROGRESS` until PostgreSQL, real transport, live Atlas exact-scope/revocation
and M01 checkpoint-redelivery evidence all pass. M04 protocol fixtures do not prove M04 completion.
